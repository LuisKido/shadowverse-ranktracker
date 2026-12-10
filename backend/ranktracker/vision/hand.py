"""Read my hand from a frame (ticket 14 of phase 2): the cards at the bottom right, each
with its cost and which card it is, and the hand counter at the bottom left.

The cards overlap: of each one shows its green cost circle (top left), the start of
its name and a strip of its art. In my turn the hand is small (circles ~33 px wide,
~123 apart); in the opponent's it is larger and fans out (~50 px, ~200 apart); a card
under the mouse grows. So each card is found by its cost circle, and where its art is
read, and at what scale, follows from the circle's size. The art is looked for in the
candidates' art as the follower's portrait is on the field (vision/art.py)."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

import cv2
import numpy as np

from ranktracker.latam import Card
from ranktracker.vision.art import ArtLibrary
from ranktracker.vision.field import DigitReader
from ranktracker.vision.screen import REFERENCE_SIZE

HAND_ZONE = (380, 820, 1880, 1080)
"""(x0, y0, x1, y1) where the cost circles of my hand can be, in reference pixels."""
CIRCLE_HSV = ((35, 120, 90), (85, 255, 255))
"""The green of a cost circle's fill (OpenCV HSV)."""
MIN_CIRCLE_AREA = 300
"""Green pixels of the smallest circle (in my turn: ~670 around its number)."""
CIRCLE_ROUNDNESS = (0.8, 1.25)
"""Width over height of a cost circle."""
ART_PATCH = (0.9, 3.5, 1.3, 4.0)
"""(x0, x1, y0, y1) of the art read from a card, from its circle's top left, in circle
diameters: right of its attack badge and below its name, left of the next card."""
ART_SCALE_PER_DIAMETER = 29.0
"""The art library keeps a card's art at a quarter of its size: a card whose circle is
d px wide shows its art 1/(29/d) times as large as kept."""
PATCH_SCALES = (0.85, 0.92, 1.0, 1.08, 1.16)
"""Around the expected scale, as a card under the mouse grows."""
CLEAR_SCORE = 0.7
"""A card's art matches its own at ~0.75-0.95 and other cards' at ~0.65 at most."""
CLEAR_MARGIN = 0.1
"""How much better than any other card the best one must be to be certain."""
DOUBT_SCORE = 0.6
"""Below this even the likeliest candidate is not shown: unrelated art scores up to ~0.64."""

COUNTER = (86, 1005, 122, 1050)
"""(x0, y0, x1, y1) of the number of cards in my hand, bottom left: white on dark blue,
first of the counters (hand, deck, shadows)."""
BADGE_SIZE = (44, 48)
"""(width, height) a cost circle is resized to before reading its number: about a
follower's attack badge, whose digits (the same font) read it."""

Candidates = Mapping[int, str]
"""card_id -> art hash."""


@dataclass(frozen=True)
class HandCard:
    x: int
    """Left of its cost circle, in reference x: where it is in the hand."""
    diameter: int
    """Of its cost circle: larger in the opponent's turn and under the mouse."""
    cost: int | None
    """As shown, maybe reduced; None if not read."""
    card_id: int | None
    """None: no candidate looks like it."""
    doubtful: bool
    """card_id is the likeliest candidate, but not clearly it."""


@dataclass(frozen=True)
class Hand:
    count: int | None
    """What the hand counter says; None if not read."""
    cards: list[HandCard]
    """Left to right."""


@dataclass(frozen=True)
class _Circle:
    x: int
    y: int
    diameter: int


def hand_tiers(in_list: Iterable[int], played: Iterable[int], cards: Iterable[Card]) -> list[Candidates]:
    """Where to look for the cards of my hand, nearest first: the cards of my list, what
    they make and what I played; then every card of their classes, and the neutrals.
    Without a list or plays, every card. Each tier holds the one before (see
    candidate_tiers in vision/art.py)."""
    by_id = {card.card_id: card for card in cards if card.card_image_hash}
    mine = [by_id[card_id] for card_id in dict.fromkeys([*in_list, *played]) if card_id in by_id]
    near = {card.card_id for card in mine} | {related for card in mine for related in card.related_card_ids if related in by_id}
    classes = {card.class_id for card in mine} - {0}
    tiers = [near, near | {card_id for card_id, card in by_id.items() if card.class_id in classes | {0}}] if mine else [set(by_id)]
    chosen: list[Candidates] = []
    for tier in tiers:
        if tier and (not chosen or tier != set(chosen[-1])):
            chosen.append({card_id: by_id[card_id].card_image_hash for card_id in sorted(tier)})
    return chosen


class HandReader:
    def __init__(self, library: ArtLibrary, digits: DigitReader | None = None) -> None:
        self._library = library
        self._digits = digits or DigitReader.load()

    def read(self, frame_bgr: np.ndarray, tiers: Sequence[Candidates]) -> Hand:
        """tiers: where to look for each card, nearest first (my list and what its cards
        make, then the rest of my classes): a card clearly found in a tier is not looked
        for in the next."""
        frame_bgr = _reference_size(frame_bgr)
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        cards = []
        for circle in _circles(frame_bgr):
            card_id, doubtful = self._identify(_art_patch(gray, circle), circle.diameter, tiers)
            cost = self._digits.read(
                cv2.resize(frame_bgr[circle.y : circle.y + circle.diameter, circle.x : circle.x + circle.diameter], BADGE_SIZE)
            )
            cards.append(HandCard(x=circle.x, diameter=circle.diameter, cost=cost, card_id=card_id, doubtful=doubtful))
        x0, y0, x1, y1 = COUNTER
        return Hand(count=self._digits.read(frame_bgr[y0:y1, x0:x1]), cards=cards)

    def _identify(self, patch: np.ndarray | None, diameter: int, tiers: Sequence[Candidates]) -> tuple[int | None, bool]:
        if patch is None:
            return None, False
        scores: dict[str, float | None] = {}
        likeliest = (-1.0, None)
        for candidates in tiers:
            scored = []
            for card_id, art_hash in candidates.items():
                if art_hash not in scores:
                    art = self._library.load(art_hash)
                    scores[art_hash] = None if art is None else _best_match(art, patch, ART_SCALE_PER_DIAMETER / diameter)
                if scores[art_hash] is not None:
                    scored.append((scores[art_hash], card_id))
            if not scored:
                continue
            score, card_id = max(scored)
            likeliest = max(likeliest, (score, card_id), key=lambda each: each[0])
            runner_up = max((other for other, other_id in scored if other_id != card_id), default=0.0)
            if score >= CLEAR_SCORE and score - runner_up >= CLEAR_MARGIN:
                return card_id, False
        score, card_id = likeliest
        return (card_id, True) if score >= DOUBT_SCORE else (None, False)


def _circles(frame_bgr: np.ndarray) -> list[_Circle]:
    x0, y0, x1, y1 = HAND_ZONE
    zone = cv2.cvtColor(frame_bgr[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(zone, *CIRCLE_HSV)
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    circles = []
    for x, y, width, height, area in stats[1:count]:
        if area >= MIN_CIRCLE_AREA and CIRCLE_ROUNDNESS[0] <= width / height <= CIRCLE_ROUNDNESS[1]:
            circles.append(_Circle(x=int(x0 + x), y=int(y0 + y), diameter=int(max(width, height))))
    return sorted(circles, key=lambda circle: circle.x)


def _art_patch(gray: np.ndarray, circle: _Circle) -> np.ndarray | None:
    left, right, top, bottom = (int(round(fraction * circle.diameter)) for fraction in ART_PATCH)
    patch = gray[circle.y + top : circle.y + bottom, circle.x + left : circle.x + right]
    return patch if patch.size and min(patch.shape) >= 16 else None


def _best_match(art: np.ndarray, patch: np.ndarray, scale: float) -> float:
    best = -1.0
    for factor in PATCH_SCALES:
        template = cv2.resize(patch, None, fx=scale * factor, fy=scale * factor, interpolation=cv2.INTER_AREA)
        if template.shape[0] >= art.shape[0] or template.shape[1] >= art.shape[1]:
            continue
        best = max(best, float(cv2.matchTemplate(art, template, cv2.TM_CCOEFF_NORMED).max()))
    return best


def _reference_size(frame_bgr: np.ndarray) -> np.ndarray:
    height, width = frame_bgr.shape[:2]
    if (width, height) == REFERENCE_SIZE:
        return frame_bgr
    return cv2.resize(frame_bgr, REFERENCE_SIZE, interpolation=cv2.INTER_LINEAR)
