"""Seam: a frame -> the VS screen shown when a match is found, with each player's name
and points (PM) (ticket 32 of phase 2).

Real frames live in samples/fixtures/vs/ (ignored by Git); those tests are skipped
without them or without Windows OCR."""

import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from ranktracker.vision.ocr import OcrLine
from ranktracker.vision.screen import ScreenState
from ranktracker.vision.versus import Versus, VersusReader, VersusSide, VersusWatcher

VS_DIR = Path(os.environ.get("RANKTRACKER_SAMPLE_VS", Path(__file__).resolve().parents[2] / "samples" / "fixtures" / "vs"))

REAL = {
    "vs_2026-12-10_34m36.77s": Versus(VersusSide("Kido", 15911), VersusSide("Kennn", 8279)),
    "vs_entrada_2026-12-10_34m35.52s": None,  # the VS art, before the players' bar shows
    "buscando_2026-12-10_34m20.50s": None,  # still looking for a match
}
AVAILABLE = [name for name in REAL if (VS_DIR / f"{name}.jpg").is_file()]


def load(name: str) -> np.ndarray:
    return cv2.imdecode(np.fromfile(VS_DIR / f"{name}.jpg", dtype=np.uint8), cv2.IMREAD_COLOR)


@pytest.fixture(scope="module")
def real_reader() -> VersusReader:
    from ranktracker.vision.ocr import OcrUnavailable, WindowsOcr

    try:
        return VersusReader(WindowsOcr())
    except OcrUnavailable as error:
        pytest.skip(str(error))


@pytest.mark.skipif(not AVAILABLE, reason=f"no VS frames in {VS_DIR}")
@pytest.mark.parametrize("name", AVAILABLE)
def test_real_frames_show_each_players_name_and_points(real_reader, name):
    assert real_reader.read(load(name)) == REAL[name]


def test_frames_of_another_resolution_are_read_at_the_reference_size(real_reader):
    name = "vs_2026-12-10_34m36.77s"
    if name not in AVAILABLE:
        pytest.skip(f"no {name} in {VS_DIR}")

    assert real_reader.read(cv2.resize(load(name), (1280, 720))) == REAL[name]



def test_an_opponent_with_five_digit_points_is_read_whole(real_reader):
    """The opponent's points start next to the middle (x 1073) and grow to the right: a
    5-digit number nearly reaches the group icon. My 15911 is moved there to see it."""
    name = "vs_2026-12-10_34m36.77s"
    if name not in AVAILABLE:
        pytest.skip(f"no {name} in {VS_DIR}")
    frame = load(name)
    frame[960:1012, 1073:1198] = frame[960:1012, 755:880].copy()

    assert real_reader.read(frame).opponent.points == 15911

class FakeOcr:
    """Answers each crop with the next lines given, in the reader's order: my name, my
    points, the opponent's name, the opponent's points."""

    def __init__(self, *answers: str | None) -> None:
        self._answers = list(answers)

    def read_lines(self, image_bgr: np.ndarray) -> list[OcrLine]:
        text = self._answers.pop(0)
        return [] if text is None else [OcrLine(text, 0, 0, 10, 10)]


class AlwaysVersus(VersusReader):
    def is_versus(self, frame_bgr: np.ndarray) -> bool:
        return True


BLANK = np.zeros((1080, 1920, 3), dtype=np.uint8)


def test_points_keep_only_their_digits_and_an_unreadable_field_is_none():
    reader = AlwaysVersus(FakeOcr("  Kido ", "15.911", None, "PM"))

    assert reader.read(BLANK) == Versus(VersusSide("Kido", 15911), VersusSide(None, None))


def test_a_blank_frame_is_not_the_vs_screen():
    assert VersusReader(FakeOcr()).read(BLANK) is None


def reading(*versus: Versus | None):
    answers = list(versus)
    return lambda frame: answers.pop(0)


def test_the_watcher_fills_what_a_frame_missed_with_the_next_frames_of_the_same_screen():
    """The players' bar fades in: the first frame may miss a name."""
    shown = []
    watcher = VersusWatcher(
        reading(Versus(VersusSide(None, 15911), VersusSide("Kennn", 8279)), Versus(VersusSide("Kido", 15911), VersusSide("Kennn", None))),
        lambda second, versus: shown.append((second, versus)),
    )

    watcher.observe(10.0, BLANK, ScreenState.UNKNOWN)
    watcher.observe(10.25, BLANK, ScreenState.UNKNOWN)

    assert shown[-1] == (10.25, Versus(VersusSide("Kido", 15911), VersusSide("Kennn", 8279)))


def test_a_new_vs_screen_starts_afresh():
    shown = []
    watcher = VersusWatcher(
        reading(Versus(VersusSide("Kido", 15911), VersusSide("Kennn", 8279)), Versus(VersusSide("Kido", 15930), VersusSide(None, 9000))),
        lambda second, versus: shown.append((second, versus)),
    )

    watcher.observe(10.0, BLANK, ScreenState.UNKNOWN)
    watcher.observe(400.0, BLANK, ScreenState.UNKNOWN)  # the next match

    assert shown[-1] == (400.0, Versus(VersusSide("Kido", 15930), VersusSide(None, 9000)))


def test_the_watcher_only_looks_while_the_screen_is_not_a_match_screen():
    shown = []
    watcher = VersusWatcher(reading(), lambda second, versus: shown.append(versus))

    for state in (ScreenState.MULLIGAN, ScreenState.MY_TURN, ScreenState.OPPONENT_TURN, ScreenState.VICTORY):
        watcher.observe(1.0, BLANK, state)  # reading() would fail if asked

    assert shown == []


def test_frames_that_are_not_the_vs_screen_show_nothing():
    shown = []
    watcher = VersusWatcher(reading(None, None), lambda second, versus: shown.append(versus))

    watcher.observe(1.0, BLANK, ScreenState.UNKNOWN)
    watcher.observe(1.25, BLANK, ScreenState.UNKNOWN)

    assert shown == []



def test_each_field_takes_the_longest_reading_seen_twice():
    """The light in the middle of the VS screen passes behind the opponent's points and
    hides some digits now and then: as live read MrDeath's 49461 (ticket 32)."""
    read = [49461, 946, 946, 49461, 9461, 946, 96, 49461, 946, 6, 946, 96, 960, 946, 49461]
    names = ["Kido"] * 14 + ["Ido"]
    shown = []
    watcher = VersusWatcher(
        reading(*(Versus(VersusSide(name, 16773), VersusSide("MrDeath", points)) for name, points in zip(names, read))),
        lambda second, versus: shown.append(versus),
    )

    for index in range(len(read)):
        watcher.observe(10.0 + index * 0.25, BLANK, ScreenState.UNKNOWN)

    assert shown[-1] == Versus(VersusSide("Kido", 16773), VersusSide("MrDeath", 49461))


def test_a_reading_seen_once_counts_while_nothing_is_seen_twice():
    shown = []
    watcher = VersusWatcher(
        reading(Versus(VersusSide("Kido", 16773), VersusSide("MrDeath", 946))),
        lambda second, versus: shown.append(versus),
    )

    watcher.observe(10.0, BLANK, ScreenState.UNKNOWN)

    assert shown[-1].opponent.points == 946
