"""Scan a recording and list the matches it contains.

    python -m ranktracker.vision.scan "samples/grabaciones/partida.mp4"
"""

import argparse
import os
import sys
import time
from collections.abc import Sequence

from sqlalchemy import create_engine

from ranktracker.app import DEFAULT_DATABASE_URL
from ranktracker.catalog import CardCatalog
from ranktracker.latam import Card
from ranktracker.vision.card_reader import CardPlayReader
from ranktracker.vision.cards import CardNameMatcher
from ranktracker.vision.detector import MatchDetector
from ranktracker.vision.mulligan import MulliganReader
from ranktracker.vision.ocr import OcrUnavailable, WindowsOcr
from ranktracker.vision.report import format_report
from ranktracker.vision.screen import FrameClassifier
from ranktracker.vision.timeline import DEFAULT_IDLE_GAP
from ranktracker.vision.video import sample_frames


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lista las Partidas de una grabación.")
    parser.add_argument("video", help="grabación de OBS (MKV o MP4)")
    parser.add_argument("--every", type=float, default=0.25, help="segundos entre fotogramas analizados")
    parser.add_argument("--sin-cartas", action="store_true", help="no leer las Cartas jugadas (más rápido)")
    parser.add_argument("--idle-gap", type=float, default=DEFAULT_IDLE_GAP, help="segundos sin Turnos que cierran una Partida")
    args = parser.parse_args(argv)

    detector = new_detector(None if args.sin_cartas else catalog_cards(), args.idle_gap)
    started = time.monotonic()
    frames = 0
    for second, frame in sample_frames(args.video, args.every):
        detector.feed(second, frame)
        frames += 1
    print(format_report(detector.matches()))
    print(f"\n{frames} fotogramas analizados en {time.monotonic() - started:.0f} s.", file=sys.stderr)
    return 0


def catalog_cards() -> list[Card]:
    """Every card of the local catalog (the app's database)."""
    engine = create_engine(os.environ.get("RANKTRACKER_DATABASE_URL", DEFAULT_DATABASE_URL))
    return CardCatalog(engine).search()


def new_detector(cards: list[Card] | None, idle_gap: float) -> MatchDetector:
    """A detector that reads turns, and with `cards` (the catalog) also the cards played
    and the mulligan."""
    reading = _ocr_and_matcher(cards) if cards is not None else None
    if reading is None:
        return MatchDetector(FrameClassifier(), None, idle_gap=idle_gap)
    ocr, matcher = reading
    generated = {card.card_id for card in cards if card.is_token}
    return MatchDetector(
        FrameClassifier(),
        CardPlayReader(ocr, matcher, generated=generated),
        idle_gap=idle_gap,
        mulligan_reader=MulliganReader(ocr, matcher),
    )


def card_reader(cards: list[Card] | None = None) -> CardPlayReader | None:
    cards = catalog_cards() if cards is None else cards
    reading = _ocr_and_matcher(cards)
    if reading is None:
        return None
    ocr, matcher = reading
    return CardPlayReader(ocr, matcher, generated={card.card_id for card in cards if card.is_token})


def _ocr_and_matcher(cards: list[Card]) -> tuple[WindowsOcr, CardNameMatcher] | None:
    """What reading card names needs, or None (after saying why) when it is not possible."""
    try:
        ocr = WindowsOcr()
    except OcrUnavailable as error:
        print(f"Sin lectura de Cartas: {error}", file=sys.stderr)
        return None
    if not cards:
        print("Sin lectura de Cartas: el catálogo está vacío (sincronízalo desde la app).", file=sys.stderr)
        return None
    return ocr, CardNameMatcher({card.card_id: card.name for card in cards})


if __name__ == "__main__":
    raise SystemExit(main())
