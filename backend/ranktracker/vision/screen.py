"""What a single frame of the game shows.

Template matching on fixed regions of the frame, normalized to 1920x1080 (the
templates were cropped at that resolution; see templates/README.md)."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import cv2
import numpy as np

TEMPLATES_DIR = Path(__file__).parent / "templates"
REFERENCE_SIZE = (1920, 1080)
MATCH_THRESHOLD = 0.6


class ScreenState(Enum):
    MULLIGAN = "mulligan"
    MY_TURN = "my_turn"
    OPPONENT_TURN = "opponent_turn"
    MY_TURN_START = "my_turn_start"
    """The "TU TURNO" banner; the button may still show the previous turn."""
    OPPONENT_TURN_START = "opponent_turn_start"
    """The "TURNO DEL RIVAL" banner."""
    VICTORY = "victory"
    DEFEAT = "defeat"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class _Region:
    """A search area in reference coordinates (x0, y0, x1, y1), matched at `scale`."""

    x0: int
    y0: int
    x1: int
    y1: int
    scale: float = 1.0
    template_scales: tuple[float, ...] = (1.0,)


# The banner that opens each turn: "TU TURNO" / "TURNO DEL RIVAL". It shows 2-3 s
# before the turn button changes, so it is checked first. It zooms in as it appears.
_TURN_BANNER = _Region(200, 380, 1720, 640, scale=0.5, template_scales=(0.9, 1.0, 1.1))
# The turn button on the right: "Terminar turno" (blue; "TU TURNO" in a replay),
# "Turno del rival" (red), and "Aceptar" during the mulligan.
_BUTTON = _Region(1580, 380, 1900, 640)
# The header of the result screen: "VICTORIA" or "RESULTADO". Large text, so it is
# matched at a quarter of the resolution and with some tolerance to its size.
_RESULT_HEADER = _Region(400, 0, 1520, 260, scale=0.25, template_scales=(0.9, 1.0, 1.1))


@dataclass(frozen=True)
class _Template:
    state: ScreenState
    region: _Region
    images: tuple[np.ndarray, ...]


def _load(name: str, region: _Region) -> tuple[np.ndarray, ...]:
    image = cv2.imread(str(TEMPLATES_DIR / f"{name}.png"), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise FileNotFoundError(TEMPLATES_DIR / f"{name}.png")
    return tuple(_rescale(image, region.scale * factor) for factor in region.template_scales)


def _rescale(image: np.ndarray, factor: float) -> np.ndarray:
    if factor == 1.0:
        return image
    return cv2.resize(image, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)


class FrameClassifier:
    def __init__(self) -> None:
        self._groups = [
            [
                _Template(ScreenState.MY_TURN_START, _TURN_BANNER, _load("banner_my_turn", _TURN_BANNER)),
                _Template(ScreenState.OPPONENT_TURN_START, _TURN_BANNER, _load("banner_opponent_turn", _TURN_BANNER)),
            ],
            [
                _Template(ScreenState.MY_TURN, _BUTTON, _load("turn_mine", _BUTTON)),
                # In a replay the button shows "TU TURNO" instead of "Terminar turno".
                _Template(ScreenState.MY_TURN, _BUTTON, _load("turn_mine_replay", _BUTTON)),
                _Template(ScreenState.OPPONENT_TURN, _BUTTON, _load("turn_opponent", _BUTTON)),
                _Template(ScreenState.MULLIGAN, _BUTTON, _load("mulligan_accept", _BUTTON)),
            ],
            [
                _Template(ScreenState.VICTORY, _RESULT_HEADER, _load("result_victory", _RESULT_HEADER)),
                _Template(ScreenState.DEFEAT, _RESULT_HEADER, _load("result_defeat", _RESULT_HEADER)),
            ],
        ]

    def classify(self, frame_bgr: np.ndarray) -> ScreenState:
        gray = cv2.cvtColor(_normalize(frame_bgr), cv2.COLOR_BGR2GRAY)
        for group in self._groups:
            region = group[0].region
            area = _rescale(gray[region.y0 : region.y1, region.x0 : region.x1], region.scale)
            if float(area.std()) < 1.0:
                continue  # flat area: normalized correlation is meaningless
            scores = [(max(_score(area, image) for image in template.images), template.state) for template in group]
            score, state = max(scores, key=lambda item: item[0])
            if score >= MATCH_THRESHOLD:
                return state
        return ScreenState.UNKNOWN


def _normalize(frame_bgr: np.ndarray) -> np.ndarray:
    height, width = frame_bgr.shape[:2]
    if (width, height) == REFERENCE_SIZE:
        return frame_bgr
    return cv2.resize(frame_bgr, REFERENCE_SIZE, interpolation=cv2.INTER_LINEAR)


def _score(area: np.ndarray, template: np.ndarray) -> float:
    if template.shape[0] > area.shape[0] or template.shape[1] > area.shape[1]:
        return -1.0
    return float(cv2.matchTemplate(area, template, cv2.TM_CCOEFF_NORMED).max())
