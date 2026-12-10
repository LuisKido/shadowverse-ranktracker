"""Follow the game while it is played: turns and card plays as they happen, and a
summary when each match ends. Captures the game window itself (Windows Graphics
Capture), so nothing has to be recording.

    python -m ranktracker.vision.live
    python -m ranktracker.vision.live --video "samples/grabaciones/partida.mp4"
    python -m ranktracker.vision.live --campo     also shows the field and my hand as they change

It always reads the VS screen shown when a match is found: both players' names and points.
"""

import argparse
import ctypes
import os
import re
import shutil
import sys
import threading
import time
from collections import deque
from collections.abc import Callable, Iterable, Iterator, Sequence
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

import cv2
import httpx2
import numpy as np

from ranktracker.catalog import normalize_for_search
from ranktracker.latam import Card
from ranktracker.vision.cards import MatchedCard
from ranktracker.vision.detector import MatchDetector, new_events
from ranktracker.vision.field_watch import CombatEvent, Named
from ranktracker.vision.screen import ScreenState
from ranktracker.vision.recording import AppRecorder
from ranktracker.vision.report import clock, format_report
from ranktracker.vision.scan import catalog_cards, new_detector
from ranktracker.vision.timeline import DEFAULT_IDLE_GAP, DetectedMatch
from ranktracker.vision.versus import Versus
from ranktracker.vision.video import sample_frames

CAPTURES_DIR = Path(__file__).resolve().parents[3] / "samples" / "capturas"
HISTORY_SECONDS = 30.0
DEFAULT_APP_URL = "http://127.0.0.1:8000"
SAVE_KEY = "g"
KEPT_CAPTURES = 5
"""Saved captures kept: older ones are removed when one is saved, so they do not pile up
(~70 MB each)."""
CAPTURE_FOLDER = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}")

GAME_PROCESS_HINT = "shadowverse"
"""The game window is found by its executable name, not its title, so a terminal or
folder called "Shadowverse ..." is never captured by mistake."""


def follow(
    frames: Iterable[tuple[float, object]],
    detector: MatchDetector,
    write: Callable[[str], None],
    record: Callable[[DetectedMatch, bool], None] | None = None,
    watch: Callable[[float, object, ScreenState], None] | None = None,
    deal: Callable[[list[MatchedCard]], None] | None = None,
) -> None:
    """Feed every frame to the detector, print what is new, and hand the match in
    progress and each finished match to `record` (match, finished), each frame with
    its screen to `watch`, and the cards dealt while the mulligan is chosen to `deal`."""
    seen: set = set()
    finished = 0
    for second, frame in frames:
        state = detector.feed(second, frame)
        if watch is not None:
            watch(second, frame, state)
        if deal is not None:
            dealt = detector.dealt()
            if dealt is not None:
                deal(dealt)
        for line in new_events(detector.matches(), seen):
            write(line)
        for match in detector.pop_finished():
            finished += 1
            if record is not None:
                record(match, True)
            write("\n" + format_report([match], first_number=finished) + "\n")
        if record is not None:
            in_progress = detector.matches()
            if in_progress:
                record(in_progress[-1], False)


def played_by_side(matches: Sequence[DetectedMatch]) -> dict[str, tuple[int, ...]]:
    """The cards each side played in the match in progress (the last one), in order:
    where its followers are looked for first (ticket 27 of phase 2)."""
    plays = matches[-1].plays if matches else []
    return {
        side: tuple(play.card_id for play in plays if play.player == side and play.kind == "card_play")
        for side in ("me", "opponent")
    }


class FrameHistory:
    """The frames of the last `seconds`, kept as JPEG, to save when the detector got
    something wrong."""

    def __init__(self, seconds: float) -> None:
        self._seconds = seconds
        self._frames: deque[tuple[float, bytes]] = deque()

    def add(self, second: float, frame: np.ndarray) -> None:
        ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if ok:
            self._frames.append((second, jpeg.tobytes()))
        while self._frames and self._frames[0][0] < second - self._seconds:
            self._frames.popleft()

    def save(self, folder: Path) -> list[Path]:
        folder.mkdir(parents=True, exist_ok=True)
        saved = []
        for second, jpeg in list(self._frames):
            minutes, seconds = divmod(second, 60)
            path = folder / f"{int(minutes):02d}m{seconds:05.2f}s.jpg"
            path.write_bytes(jpeg)
            saved.append(path)
        return saved


def prune_captures(directory: Path, keep: int = KEPT_CAPTURES) -> list[Path]:
    """Removes the saved captures (folders named by the time they were saved) but the
    latest `keep`; other folders are left alone. Returns the ones removed."""
    saved = sorted(path for path in directory.iterdir() if path.is_dir() and CAPTURE_FOLDER.fullmatch(path.name))
    old = saved[: max(0, len(saved) - keep)]
    for folder in old:
        shutil.rmtree(folder)
    return old


def paced(frames: Iterable[tuple[float, np.ndarray]], speed: float) -> Iterator[tuple[float, np.ndarray]]:
    """Play a recording as if it were live, `speed` times faster than real time."""
    started = time.monotonic()
    for second, frame in frames:
        delay = second / speed - (time.monotonic() - started)
        if delay > 0:
            time.sleep(delay)
        yield second, frame


# --- Window capture (Windows only) ---------------------------------------------------

_user32 = ctypes.windll.user32 if sys.platform == "win32" else None
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_DWMWA_EXTENDED_FRAME_BOUNDS = 9
NO_IMAGE_WARNING = 5.0


def visible_windows() -> list[tuple[int, str, str]]:
    """(hwnd, title, executable name) of the visible top-level windows with a title."""
    windows = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def collect(hwnd, _):
        if _user32.IsWindowVisible(hwnd):
            length = _user32.GetWindowTextLengthW(hwnd)
            if length:
                title = ctypes.create_unicode_buffer(length + 1)
                _user32.GetWindowTextW(hwnd, title, length + 1)
                windows.append((hwnd, title.value, _executable(hwnd)))
        return True

    _user32.EnumWindows(collect, 0)
    return windows


def _executable(hwnd: int) -> str:
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    process = ctypes.windll.kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not process:
        return ""
    try:
        size = wintypes.DWORD(1024)
        path = ctypes.create_unicode_buffer(size.value)
        if not ctypes.windll.kernel32.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size)):
            return ""
        return os.path.basename(path.value)
    finally:
        ctypes.windll.kernel32.CloseHandle(process)


def find_game_window(title: str | None) -> tuple[int, str, str] | None:
    for window in visible_windows():
        _, window_title, executable = window
        if title is not None:
            if title.lower() in window_title.lower():
                return window
        elif GAME_PROCESS_HINT in executable.lower():
            return window
    return None


def _client_crop(hwnd: int) -> tuple[int, int, int, int]:
    """Where the game's client area sits inside the captured window image (left, top,
    width, height), leaving out the title bar and borders of a windowed game."""
    frame = wintypes.RECT()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(
        hwnd, _DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(frame), ctypes.sizeof(frame)
    )
    client = wintypes.RECT()
    _user32.GetClientRect(hwnd, ctypes.byref(client))
    origin = wintypes.POINT(0, 0)
    _user32.ClientToScreen(hwnd, ctypes.byref(origin))
    return origin.x - frame.left, origin.y - frame.top, client.right, client.bottom


def capture_window(hwnd: int, every: float) -> Iterator[tuple[float, np.ndarray]]:
    """The window's latest frame every `every` seconds, until the window closes.
    Windows only delivers a frame when the window changes, so a still screen repeats
    the last one."""
    from windows_capture import WindowsCapture

    latest: list[np.ndarray | None] = [None]
    lock = threading.Lock()
    closed = threading.Event()
    capture = WindowsCapture(cursor_capture=False, draw_border=False, window_hwnd=hwnd)

    @capture.event
    def on_frame_arrived(frame, capture_control):
        image = frame.frame_buffer[..., :3].copy()  # BGRA view, valid only during this call
        with lock:
            latest[0] = image

    @capture.event
    def on_closed():
        closed.set()

    control = capture.start_free_threaded()
    started = time.monotonic()
    crop = _client_crop(hwnd)
    warned = False
    try:
        while not closed.is_set():
            tick = time.monotonic()
            with lock:
                image = latest[0]
            if image is not None:
                yield tick - started, _cropped(image, crop)
            elif tick - started > NO_IMAGE_WARNING and not warned:
                print("Todavía no llega imagen de la ventana (¿está minimizada?).", file=sys.stderr)
                warned = True
            time.sleep(max(0.0, every - (time.monotonic() - tick)))
    finally:
        control.stop()


def _cropped(image: np.ndarray, crop: tuple[int, int, int, int]) -> np.ndarray:
    left, top, width, height = crop
    if width <= 0 or height <= 0 or left + width > image.shape[1] or top + height > image.shape[0]:
        return image
    return image[top : top + height, left : left + width]


# --- Command line --------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sigue la Partida en vivo desde la ventana del juego.")
    parser.add_argument("--ventana", help="parte del título de la ventana a capturar (por defecto, la del juego)")
    parser.add_argument("--video", help="simular en vivo con una grabación en lugar de la ventana")
    parser.add_argument("--velocidad", type=float, default=1.0, help="con --video: veces más rápido que en tiempo real")
    parser.add_argument("--every", type=float, default=0.25, help="segundos entre fotogramas analizados")
    parser.add_argument("--sin-cartas", action="store_true", help="no leer las Cartas jugadas")
    parser.add_argument("--idle-gap", type=float, default=DEFAULT_IDLE_GAP, help="segundos sin Turnos que cierran una Partida")
    parser.add_argument("--mazo", help="fija el Mazo por su nombre o parte de él (por defecto, el elegido en la app en cada Partida)")
    parser.add_argument("--lista", type=int, help="fija la Lista por su id (por defecto, la elegida en la app en cada Partida)")
    parser.add_argument("--app", default=DEFAULT_APP_URL, help="dirección del backend de la app")
    parser.add_argument("--sin-app", action="store_true", help="solo mostrar en consola, sin registrar en la app")
    parser.add_argument("--campo", action="store_true", help="mostrar también el campo (Seguidores y defensa de los líderes) y tu mano")
    args = parser.parse_args(argv)

    cards = catalog_cards()
    record = deal = publish_field = combat = publish_hand = remember_versus = None
    my_list: Callable[[], list[int]] = lambda: []
    if not args.sin_app:
        recording = _app_recording(args.app, args.mazo, args.lista, cards)
        if recording is None:
            return 1
        record, deal, publish_field, combat, publish_hand, my_list, remember_versus = recording

    if args.video:
        frames = paced(sample_frames(args.video, args.every), args.velocidad)
        print(f"Simulando en vivo: {args.video} (x{args.velocidad:g})")
    else:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # per-monitor v2
        window = find_game_window(args.ventana)
        if window is None:
            print("No encontré la ventana del juego. Ventanas visibles:", file=sys.stderr)
            for _, title, executable in visible_windows():
                print(f"  {title}  [{executable}]", file=sys.stderr)
            print('Ábrelo, o indica la ventana con --ventana "parte del título".', file=sys.stderr)
            return 1
        hwnd, title, executable = window
        print(f"Capturando: {title} [{executable}]")
        frames = _announce_size(capture_window(hwnd, args.every))

    detector = new_detector(None if args.sin_cartas else cards, args.idle_gap)
    frames = _saving_on_key(frames, FrameHistory(HISTORY_SECONDS))
    print(f"Esperando una Partida... (G guarda las imágenes de los últimos {HISTORY_SECONDS:g} s; Ctrl+C para salir)\n")
    try:
        watchers = [_versus_watch(remember_versus)]
        if args.campo:
            played = lambda: played_by_side(detector.matches())
            watchers.append(_field_watch(cards, publish_field, played, combat))
            watchers.append(_hand_watch(cards, publish_hand, my_list, lambda: played()["me"]))
        watch = _both(*(watcher for watcher in watchers if watcher is not None))
        follow(frames, detector, lambda line: print(line, flush=True), record, watch, deal)
    except KeyboardInterrupt:
        pass
    unfinished = detector.matches()
    if unfinished:
        print("\nPartida sin terminar:\n" + format_report(unfinished))
    return 0


def _versus_watch(
    remember: Callable[[float, Versus], None] | None,
) -> Callable[[float, np.ndarray, ScreenState], None] | None:
    """Reads the VS screen shown when a match is found (ticket 32), says who plays, and
    hands it to `remember` (the app's recorder, which sends it with the match). None
    without Windows OCR."""
    from ranktracker.vision.ocr import OcrUnavailable, WindowsOcr
    from ranktracker.vision.versus import VersusReader, VersusWatcher

    try:
        reader = VersusReader(WindowsOcr())
    except OcrUnavailable as error:
        print(f"Sin OCR ({error}): no leo la pantalla VS (nombres y PM).")
        return None
    said = [""]

    def side(player) -> str:
        return f"{player.name or '?'} ({player.points if player.points is not None else '?'} PM)"

    def show(second: float, versus: Versus) -> None:
        line = f"{side(versus.me)} contra {side(versus.opponent)}"
        if line != said[0]:
            said[0] = line
            print(f"[vs {clock(second)}] {line}", flush=True)
        if remember is not None:
            remember(second, versus)

    return VersusWatcher(reader.read, show).observe


def _field_watch(
    cards: list[Card],
    publish: Callable[[dict], None] | None = None,
    played: Callable[[], dict[str, tuple[int, ...]]] = lambda: {"me": (), "opponent": ()},
    combat: Callable[[CombatEvent], None] | None = None,
) -> Callable[[float, np.ndarray, ScreenState], None]:
    """Shows the field as it changes, and hands it to `publish` (the app's live board);
    names followers by their art when it was downloaded, looking first among the cards
    their side played (`played`, asked on the frames' thread)."""
    from concurrent.futures import ThreadPoolExecutor

    from functools import lru_cache

    from ranktracker.vision.art import ART_DIR, ArtLibrary, FollowerIdentifier, candidate_tiers
    from ranktracker.vision.field import FieldReader
    from ranktracker.vision.field_watch import FieldWatcher

    identify = None
    latest = [played()]
    if any(ART_DIR.glob("*.png")):
        identifier = FollowerIdentifier(ArtLibrary())
        names = {card.card_id: card.name for card in cards}
        tiers = lru_cache(maxsize=64)(lambda ids: candidate_tiers(ids, cards))

        def identify(frame, side, follower):
            found = identifier.identify_first(frame, side, follower, tiers(latest[0][side]))
            if found is None:
                return None
            return Named(found.card_id, names[found.card_id] + (" (evolucionado)" if found.evolved else ""))
    else:
        print("Sin arte de Cartas: los Seguidores salen sin nombre (descárgalo con python -m ranktracker.vision.art).")
    naming = ThreadPoolExecutor(max_workers=1, thread_name_prefix="naming")
    watcher = FieldWatcher(FieldReader().read, lambda line: print(line, flush=True), identify, naming.submit, publish, combat)
    print("Mostrando el campo: [campo mm:ss] cuando cambia; los nombres llegan aparte.")

    def observe(second: float, frame: np.ndarray, state: ScreenState) -> None:
        latest[0] = played()
        watcher.observe(second, frame, state)

    return observe


def _hand_watch(
    cards: list[Card],
    publish: Callable[[dict], None] | None,
    my_list: Callable[[], list[int]],
    played: Callable[[], tuple[int, ...]],
) -> Callable[[float, np.ndarray, ScreenState], None] | None:
    """Shows my hand as it changes, and hands it to `publish` (the app's live board,
    ticket 14); looks for its cards first among my list in the app (`my_list`) and the
    cards I played. None without the cards' art."""
    from concurrent.futures import ThreadPoolExecutor
    from functools import lru_cache

    from ranktracker.vision.art import ART_DIR, ArtLibrary
    from ranktracker.vision.hand import HandReader, hand_tiers
    from ranktracker.vision.hand_watch import HandWatcher

    if not any(ART_DIR.glob("*.png")):
        print("Sin arte de Cartas: no leo tu mano (descárgalo con python -m ranktracker.vision.art).")
        return None
    reader = HandReader(ArtLibrary())
    names = {card.card_id: card.name for card in cards}
    tiers = lru_cache(maxsize=16)(lambda in_list, mine: hand_tiers(in_list, mine, cards))
    latest: list[tuple[tuple[int, ...], tuple[int, ...]]] = [((), ())]

    def read(frame: np.ndarray):
        in_list, mine = latest[0]
        return reader.read(frame, tiers(in_list, mine))

    reading = ThreadPoolExecutor(max_workers=1, thread_name_prefix="hand")
    watcher = HandWatcher(read, publish or (lambda hand: None), lambda line: print(line, flush=True), names.get, reading.submit)
    print("Leyendo tu mano: [mano mm:ss] cuando cambia.")

    def observe(second: float, frame: np.ndarray, state: ScreenState) -> None:
        latest[0] = (tuple(my_list()), tuple(played()))
        watcher.observe(second, frame, state)

    return observe


def _both(*watchers: Callable[[float, np.ndarray, ScreenState], None]) -> Callable[[float, np.ndarray, ScreenState], None]:
    def observe(second: float, frame: np.ndarray, state: ScreenState) -> None:
        for watch in watchers:
            watch(second, frame, state)

    return observe


def choose_deck(decks: list[dict], query: str) -> dict | None:
    """The deck named `query`, or else the only one whose name contains it (case and
    accents ignored), or None."""
    wanted = normalize_for_search(query)
    exact = [deck for deck in decks if normalize_for_search(deck["name"]) == wanted]
    found = exact or [deck for deck in decks if wanted in normalize_for_search(deck["name"])]
    return found[0] if len(found) == 1 else None


def _app_recording(
    url: str, deck_query: str | None, deck_list_id: int | None, cards: list[Card]
) -> (
    tuple[
        Callable[[DetectedMatch, bool], None],
        Callable[[list[MatchedCard]], None],
        Callable[[dict], None],
        Callable[[CombatEvent], None],
        Callable[[dict], None],
        Callable[[], list[int]],
        Callable[[float, Versus], None],
    ]
    | None
):
    """How to write the detected matches into the app, how to show it the cards dealt
    in the mulligan, the field and my hand, the cards of the list of the match in the
    app, and how to tell it the VS screen seen; or None (after saying why) when the app
    cannot be used."""
    http = httpx2.Client(base_url=url, timeout=5.0)
    try:
        http.get("/api/health").raise_for_status()
        decks = http.get("/api/decks").json()
    except httpx2.HTTPError as error:
        print(f"No pude conectarme con la app en {url} ({error}). ¿Está corriendo el backend?", file=sys.stderr)
        print("Arráncalo, o usa --sin-app para solo mirar en la consola.", file=sys.stderr)
        return None
    if deck_query is not None:
        deck = choose_deck(decks, deck_query)
        if deck is None:
            print(f'Ningún Mazo, o más de uno, tiene "{deck_query}" en el nombre. Tus Mazos:', file=sys.stderr)
            for each in decks:
                print(f"  {each['name']}", file=sys.stderr)
            return None
        deck_list_id = deck["current_list"]["id"]

    deck_list: int | Callable[[], int | None]
    if deck_list_id is not None:
        deck_name = next((deck["name"] for deck in decks if deck["current_list"]["id"] == deck_list_id), None)
        print(f"Registrando en la app ({url}) siempre con la Lista #{deck_list_id}" + (f" de {deck_name}" if deck_name else ""))
        deck_list = deck_list_id
    else:
        print(f"Registrando en la app ({url}) con la Lista elegida en la app al empezar cada Partida.")

        def deck_list() -> int | None:
            return http.get("/api/matches/defaults").json()["deck_list_id"]

    recorder = AppRecorder(
        http, deck_list, {card.card_id: (card.class_id, card.is_token) for card in cards}, lambda line: print(f"[app] {line}", flush=True)
    )
    disconnected = [False]

    def connected(send: Callable[[], None]) -> None:
        try:
            send()
            disconnected[0] = False
        except httpx2.HTTPError as error:
            if not disconnected[0]:
                print(f"[app] Se perdió la conexión con la app ({error}); sigo detectando y reintento.", flush=True)
                disconnected[0] = True

    def record(match: DetectedMatch, finished: bool) -> None:
        connected(lambda: recorder.sync(match, finished))

    def deal(cards: list[MatchedCard]) -> None:
        connected(lambda: recorder.deal(cards))

    def field(seen: dict) -> None:
        connected(lambda: recorder.field(seen))

    def combat(event: CombatEvent) -> None:
        connected(lambda: recorder.combat(event))

    def hand(seen: dict) -> None:
        connected(lambda: recorder.hand(seen))

    return record, deal, field, combat, hand, recorder.my_list, recorder.versus


def _saving_on_key(
    frames: Iterator[tuple[float, np.ndarray]], history: FrameHistory
) -> Iterator[tuple[float, np.ndarray]]:
    """Keep the recent frames and save them when G is pressed in this console, to
    review what the detector got wrong."""
    import msvcrt

    for second, frame in frames:
        history.add(second, frame)
        pressed = False
        while msvcrt.kbhit():
            pressed |= msvcrt.getwch().lower() == SAVE_KEY
        if pressed:
            folder = CAPTURES_DIR / datetime.now().strftime("%Y-%m-%d %H-%M-%S")
            saved = history.save(folder)
            removed = prune_captures(CAPTURES_DIR)
            note = f"; borré {len(removed)} más viejas (quedan las {KEPT_CAPTURES} últimas)" if removed else ""
            print(f"[{len(saved)} imágenes guardadas en {folder}{note}]", flush=True)
        yield second, frame


def _announce_size(frames: Iterator[tuple[float, np.ndarray]]) -> Iterator[tuple[float, np.ndarray]]:
    first = True
    for second, frame in frames:
        if first:
            height, width = frame.shape[:2]
            print(f"Imagen capturada: {width}×{height}" + ("" if abs(width / height - 16 / 9) < 0.02 else " (no es 16:9: la detección puede fallar)"))
            first = False
        yield second, frame


if __name__ == "__main__":
    raise SystemExit(main())
