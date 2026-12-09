"""Read the card being played from a frame.

When a card is played, the game shows it enlarged in the middle of the board with its
name in the header (x ~800-1160 at 1920x1080). The region read excludes my hand
(bottom), whose cards also show their names, the card detail panel (top left), the
effect boxes (left) and the right side, where the cards I draw flash by on their way
from the deck to my hand. A card added to the hand by an effect also shows up enlarged,
but to the right of and below where a played card settles, so names there do not count
as plays; live, one on its way to my hand shows up centred, low and in small print, and
is reported apart (ticket 09). A card whose Fanfare asks for a target is read from the
panel on the left instead."""

from collections.abc import Collection
from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np

from ranktracker.vision.cards import CardNameMatcher, MatchedCard
from ranktracker.vision.ocr import OcrLine
from ranktracker.vision.screen import REFERENCE_SIZE

PLAY_REGION = (500, 60, 1300, 840)
"""(x0, y0, x1, y1) in 1920x1080 reference coordinates."""
EDGE_MARGIN = 4
"""A line closer than this to the edge of the region is cut: the card detail panel
(top left) and the big entrance animations stick out of it."""
MIN_TEXT_HEIGHT = 20
"""The header of a played card is ~28 px tall; a card dragged from the hand shows
its name at ~14 px before it is played."""
HEADER_MAX_CENTER_X = 1120
"""The centre of a played card's name, in reference x, is ~950-1060 (it settles at ~985,
a bit to the right while zooming in), or further left for the big entrance of some
cards (~800). A card added to the hand by an effect shows it further right (~1190+)."""
HEADER_MAX_TOP = 420
"""A played card's name is at y ~150-340; a card added to the hand shows it at ~470+,
on its way down to the hand."""
SETTLED_CENTER_X = (880, 1120)
"""Where a played card's name is centred in reference x once it settles (~985)."""
SETTLED_MAX_TOP = 280
"""How low a played card's name sits once it settles (y ~220-240; while it zooms in it
is lower, ~310-340, in larger print). A generated card that does not settle there is on
its way to a hand: Prim's Nonia shows up centred but lower and smaller live (~321),
down-right in a replay (~1190, ~484), or up-left towards the opponent's hand (~770).
Cards of a deck can make a big entrance off that spot (Destructor Ardiente, ~800), so
it only applies to generated cards: one played from the hand settles there too."""
ADDED_MAX_TEXT_HEIGHT = 30
"""A card on its way to my hand shows its name centred, below where plays settle, ~24 px
tall (Nonia, live). A played card down there is still zooming in, in larger print (~38)."""
TARGET_NAME_REGION = (30, 495, 440, 555)
"""(x0, y0, x1, y1): the name line of the panel shown while a card's Fanfare waits for a
target (Odin, Destino Crepuscular). Such a card is not enlarged in the centre: it waits
on the left, with its name at ~(49, 513) in large print. Inspecting a card shows a
different panel, at the top; the effect log on the left shows names in smaller print."""
TARGET_MAX_TOP = 30
"""How far down the region (in px) the target panel's name starts: ~15-20, while the
effect log on the left shows names at ~40. Height does not tell them apart: the OCR box
of a name without descenders (Valse, Francotirador Silencioso) is ~24 px tall, like
the effect log's, while Odin's is ~32."""
READ_SCALES = (0.7, 1.0)
"""Windows OCR misses some names at one scale and finds them at another; 0.7 reads
most of them and is the fastest, so it goes first."""


class TextReader(Protocol):
    def read_lines(self, image_bgr: np.ndarray) -> list[OcrLine]: ...


@dataclass(frozen=True)
class CardSighting:
    """What a frame shows: a card being played and/or one on its way to my hand."""

    play: MatchedCard | None = None
    added: MatchedCard | None = None


class CardPlayReader:
    def __init__(self, ocr: TextReader, matcher: CardNameMatcher, generated: Collection[int] = ()) -> None:
        """`generated`: ids of the cards that effects create (catalog tokens)."""
        self._ocr = ocr
        self._matcher = matcher
        self._generated = frozenset(generated)

    def read(self, frame_bgr: np.ndarray) -> MatchedCard | None:
        """The card being played, if any."""
        return self.see(frame_bgr).play

    def see(self, frame_bgr: np.ndarray) -> CardSighting:
        """The card being played and the one on its way to my hand, from one reading."""
        frame_bgr = _reference_size(frame_bgr)
        x0, y0, x1, y1 = PLAY_REGION
        region = frame_bgr[y0:y1, x0:x1]
        for scale in READ_SCALES:
            image = region if scale == 1.0 else cv2.resize(region, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            plays, added = [], []
            for line in self._ocr.read_lines(image):
                if not _is_card_header(line, scale) or (card := self._matcher.match(line.text)) is None:
                    continue
                if _is_on_its_way_to_my_hand(line, scale):
                    added.append(card)
                elif card.card_id not in self._generated or _is_settled(line, scale):
                    plays.append(card)
            if plays or added:
                return CardSighting(play=_best(plays), added=_best(added))
        return CardSighting(play=self.read_target_panel(frame_bgr))

    def read_target_panel(self, frame_bgr: np.ndarray) -> MatchedCard | None:
        """The card waiting on the left for its Fanfare's target, if any."""
        frame_bgr = _reference_size(frame_bgr)
        x0, y0, x1, y1 = TARGET_NAME_REGION
        lines = self._ocr.read_lines(frame_bgr[y0:y1, x0:x1])
        return self._matcher.best(
            line.text for line in lines if line.y <= TARGET_MAX_TOP and line.height >= MIN_TEXT_HEIGHT
        )


def _reference_size(frame_bgr: np.ndarray) -> np.ndarray:
    height, width = frame_bgr.shape[:2]
    if (width, height) == REFERENCE_SIZE:
        return frame_bgr
    return cv2.resize(frame_bgr, REFERENCE_SIZE, interpolation=cv2.INTER_LINEAR)


def _best(cards: list[MatchedCard]) -> MatchedCard | None:
    return max(cards, key=lambda card: card.score) if cards else None


def _is_on_its_way_to_my_hand(line: OcrLine, scale: float) -> bool:
    """Centred like a played card, but below where it settles and in small print."""
    center_x = PLAY_REGION[0] + (line.x + line.width / 2) / scale
    top = PLAY_REGION[1] + line.y / scale
    return (
        SETTLED_CENTER_X[0] <= center_x <= SETTLED_CENTER_X[1]
        and top > SETTLED_MAX_TOP
        and line.height / scale < ADDED_MAX_TEXT_HEIGHT
    )


def _is_settled(line: OcrLine, scale: float) -> bool:
    """Whether a line, read at `scale`, is where a played card's name settles."""
    center_x = PLAY_REGION[0] + (line.x + line.width / 2) / scale
    top = PLAY_REGION[1] + line.y / scale
    return SETTLED_CENTER_X[0] <= center_x <= SETTLED_CENTER_X[1] and top <= SETTLED_MAX_TOP


def _is_card_header(line: OcrLine, scale: float) -> bool:
    """Whether a line, read at `scale`, can be the name of a card being played."""
    x0, y0, x1, y1 = PLAY_REGION
    left, top = line.x / scale, line.y / scale
    right, bottom = left + line.width / scale, top + line.height / scale
    inside = (
        left >= EDGE_MARGIN
        and top >= EDGE_MARGIN
        and right <= (x1 - x0) - EDGE_MARGIN
        and bottom <= (y1 - y0) - EDGE_MARGIN
    )
    center_x = x0 + (left + right) / 2
    on_its_way_to_the_hand = center_x > HEADER_MAX_CENTER_X or y0 + top > HEADER_MAX_TOP
    return inside and not on_its_way_to_the_hand and line.height / scale >= MIN_TEXT_HEIGHT
