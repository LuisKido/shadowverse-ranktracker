"""The VS screen shown when a match is found: each player's name and points (PM)
(ticket 32 of phase 2).

The screen lasts ~2 s between "Entrando a la batalla" and the board. Its art changes
with the classes, but the players' bar along the bottom does not: it is recognized by
its labels "Rango Grupo PM" on my side, and the names and points are read with OCR in
fixed regions of the frame, normalized to 1920x1080. Me on the left, the opponent on
the right. The rank and group are icons (ticket 33)."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np

from ranktracker.vision.ocr import OcrLine
from ranktracker.vision.screen import REFERENCE_SIZE, TEMPLATES_DIR, ScreenState

LABELS_SEARCH = (540, 905, 840, 975)
"""(x0, y0, x1, y1) where my side's "Rango Grupo PM" labels are looked for."""
LABELS_MIN_SCORE = 0.7
"""On the VS screen the labels score 0.96 or more; every other frame seen, 0.26 at most."""
REGIONS = {
    ("me", "name"): (210, 865, 600, 910),
    ("me", "points"): (750, 960, 900, 1012),
    ("opponent", "name"): (1320, 865, 1710, 910),
    ("opponent", "points"): (1050, 960, 1180, 1012),
}
"""(x0, y0, x1, y1) of each text, read in this order."""
OCR_SCALE = 2.0
"""The texts are small: OCR reads them better enlarged."""
SAME_SCREEN_SECONDS = 10.0
"""VS frames closer than this are the same screen: their readings fill each other in."""


class TextReader(Protocol):
    def read_lines(self, image_bgr: np.ndarray) -> list[OcrLine]: ...


@dataclass(frozen=True)
class VersusSide:
    name: str | None
    points: int | None
    """PM. None when not read."""

    def filled_by(self, other: "VersusSide") -> "VersusSide":
        """This side, with what it missed taken from `other`, and what `other` read again
        taking its place (the later frame is clearer: the bar fades in)."""
        return VersusSide(other.name or self.name, other.points if other.points is not None else self.points)


@dataclass(frozen=True)
class Versus:
    me: VersusSide
    opponent: VersusSide

    def filled_by(self, other: "Versus") -> "Versus":
        return Versus(self.me.filled_by(other.me), self.opponent.filled_by(other.opponent))


class VersusReader:
    def __init__(self, ocr: TextReader) -> None:
        self._ocr = ocr
        self._labels = cv2.imread(str(TEMPLATES_DIR / "versus_labels.png"), cv2.IMREAD_GRAYSCALE)

    def is_versus(self, frame_bgr: np.ndarray) -> bool:
        x0, y0, x1, y1 = LABELS_SEARCH
        area = cv2.cvtColor(frame_bgr[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
        if float(area.std()) < 1.0:
            return False  # flat: normalized correlation is meaningless
        return float(cv2.matchTemplate(area, self._labels, cv2.TM_CCOEFF_NORMED).max()) >= LABELS_MIN_SCORE

    def read(self, frame_bgr: np.ndarray) -> Versus | None:
        """Both players on the VS screen; None if the frame is not it."""
        frame_bgr = _reference_size(frame_bgr)
        if not self.is_versus(frame_bgr):
            return None
        texts = {key: self._text(frame_bgr, region) for key, region in REGIONS.items()}
        return Versus(
            *(VersusSide(_name(texts[(side, "name")]), _points(texts[(side, "points")])) for side in ("me", "opponent"))
        )

    def _text(self, frame_bgr: np.ndarray, region: tuple[int, int, int, int]) -> str:
        x0, y0, x1, y1 = region
        crop = cv2.resize(frame_bgr[y0:y1, x0:x1], None, fx=OCR_SCALE, fy=OCR_SCALE, interpolation=cv2.INTER_CUBIC)
        return " ".join(line.text for line in self._ocr.read_lines(crop))


class VersusWatcher:
    """Looks for the VS screen in the frames that are not of a match, and hands each
    reading, filled in with the earlier frames of the same screen, to `show`."""

    def __init__(self, read: Callable[[np.ndarray], Versus | None], show: Callable[[float, Versus], None]) -> None:
        self._read = read
        self._show = show
        self._last: tuple[float, Versus] | None = None

    def observe(self, second: float, frame_bgr: np.ndarray, state: ScreenState) -> None:
        if state is not ScreenState.UNKNOWN:
            return  # the turn button, the mulligan or the result: not the VS screen
        versus = self._read(frame_bgr)
        if versus is None:
            return
        if self._last is not None and second - self._last[0] <= SAME_SCREEN_SECONDS:
            versus = self._last[1].filled_by(versus)
        self._last = (second, versus)
        self._show(second, versus)


def _name(text: str) -> str | None:
    return text.strip() or None


def _points(text: str) -> int | None:
    digits = re.sub(r"\D", "", text)
    return int(digits) if digits else None


def _reference_size(frame_bgr: np.ndarray) -> np.ndarray:
    height, width = frame_bgr.shape[:2]
    if (width, height) == REFERENCE_SIZE:
        return frame_bgr
    return cv2.resize(frame_bgr, REFERENCE_SIZE, interpolation=cv2.INTER_LINEAR)
