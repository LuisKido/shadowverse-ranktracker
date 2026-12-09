"""Read the mulligan from the screen: the opening hand, what was returned, and the
replacements.

The mulligan screen shows the 4 cards of the opening hand in a "MANTENER" row (bottom)
and an empty "CAMBIAR" row (top). Cards to return are dragged up and stay in their
column. After "Aceptar" the returned columns are empty in the bottom row until their
replacements arrive there. The names in the card headers are small (~14-18 px at
1920x1080), so each header is cropped and enlarged before OCR."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np

from ranktracker.vision.cards import CardNameMatcher, MatchedCard
from ranktracker.vision.ocr import OcrLine
from ranktracker.vision.screen import REFERENCE_SIZE

COLUMNS = ((330, 520), (636, 826), (942, 1132), (1250, 1440))
"""(x0, x1) of each card header, in 1920x1080 reference coordinates."""
KEEP_ROW = (632, 664)
"""(y0, y1) of the headers in the "MANTENER" row."""
CHANGE_ROW = (160, 190)
"""(y0, y1) of the headers in the "CAMBIAR" row."""
ENLARGE = 2.0

Row = tuple[MatchedCard | None, ...]


class TextReader(Protocol):
    def read_lines(self, image_bgr: np.ndarray) -> list[OcrLine]: ...


@dataclass(frozen=True)
class MulliganSnapshot:
    second: float
    choosing: bool
    """Whether the player was still choosing (the "Aceptar" button was visible)."""
    keep: Row
    change: Row


@dataclass(frozen=True)
class DetectedMulligan:
    second: float
    """When the last frame read during the mulligan was seen."""
    opening_hand: list[tuple[MatchedCard, bool]]
    """The 4 cards, in screen order, each with whether it was kept."""
    replacements: list[MatchedCard]
    """One per returned card, in the order of the returned cards."""


class MulliganReader:
    def __init__(self, ocr: TextReader, matcher: CardNameMatcher) -> None:
        self._ocr = ocr
        self._matcher = matcher

    def read(self, frame_bgr: np.ndarray) -> tuple[Row, Row]:
        """The card in each column of the "MANTENER" and "CAMBIAR" rows (None where empty
        or unreadable)."""
        height, width = frame_bgr.shape[:2]
        if (width, height) != REFERENCE_SIZE:
            frame_bgr = cv2.resize(frame_bgr, REFERENCE_SIZE, interpolation=cv2.INTER_LINEAR)
        return self._row(frame_bgr, KEEP_ROW), self._row(frame_bgr, CHANGE_ROW)

    def _row(self, frame_bgr: np.ndarray, rows: tuple[int, int]) -> Row:
        y0, y1 = rows
        cells = []
        for x0, x1 in COLUMNS:
            header = cv2.resize(frame_bgr[y0:y1, x0:x1], None, fx=ENLARGE, fy=ENLARGE, interpolation=cv2.INTER_CUBIC)
            cells.append(self._matcher.best(line.text for line in self._ocr.read_lines(header)))
        return tuple(cells)


def build_mulligan(snapshots: Sequence[MulliganSnapshot]) -> DetectedMulligan | None:
    """The mulligan seen in `snapshots` (in time order), or None if any card or
    replacement was not read: better nothing than a wrong mulligan."""
    mulligan = _read_mulligan(snapshots)
    return mulligan if isinstance(mulligan, DetectedMulligan) else None


def mulligan_problem(snapshots: Sequence[MulliganSnapshot]) -> str | None:
    """Why `build_mulligan` found no mulligan in `snapshots` (in Spanish, for the
    player), or None when it found one."""
    mulligan = _read_mulligan(snapshots)
    return None if isinstance(mulligan, DetectedMulligan) else mulligan


def _read_mulligan(snapshots: Sequence[MulliganSnapshot]) -> DetectedMulligan | str:
    """The mulligan, or what was missing to build it."""
    choosing = [snapshot for snapshot in snapshots if snapshot.choosing]
    if not choosing:
        return "no vi la pantalla para elegirlo"
    last_choice = choosing[-1].second
    after = [snapshot for snapshot in snapshots if snapshot.second > last_choice]
    opening_hand: list[tuple[MatchedCard, bool]] = []
    replacements: list[MatchedCard] = []
    for column in range(len(COLUMNS)):
        seen = [
            (snapshot.keep[column] or snapshot.change[column], snapshot.change[column] is not None)
            for snapshot in choosing
            if snapshot.keep[column] or snapshot.change[column]
        ]
        if not seen:
            return f"no leí la Carta {column + 1} de la Mano inicial"
        initial = _most_common([entry for entry, _ in seen])
        returned = seen[-1][1]  # where it was the last time it was seen while choosing
        opening_hand.append((initial, not returned))
        if returned:
            arrived = [snapshot.keep[column] for snapshot in after if snapshot.keep[column]]
            if not arrived:
                return f"no alcancé a leer el Reemplazo de {initial.name} (Carta {column + 1})"
            replacements.append(_most_common(arrived))
    return DetectedMulligan(second=snapshots[-1].second, opening_hand=opening_hand, replacements=replacements)


def build_dealt(snapshots: Sequence[MulliganSnapshot]) -> list[MatchedCard] | None:
    """The 4 cards dealt, in screen order, while the player is still choosing: each
    column's card, kept or dragged to change. None until all four were read."""
    choosing = [snapshot for snapshot in snapshots if snapshot.choosing]
    dealt = []
    for column in range(len(COLUMNS)):
        seen = [snapshot.keep[column] or snapshot.change[column] for snapshot in choosing]
        seen = [entry for entry in seen if entry is not None]
        if not seen:
            return None
        dealt.append(_most_common(seen))
    return dealt


def _most_common(cards: list[MatchedCard]) -> MatchedCard:
    counts = Counter(entry.card_id for entry in cards)
    best = max(counts, key=counts.__getitem__)
    return next(entry for entry in cards if entry.card_id == best)
