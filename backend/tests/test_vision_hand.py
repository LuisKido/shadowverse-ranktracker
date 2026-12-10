"""Seam: a frame -> the cards in my hand, as the game shows them at the bottom right: each
with its cost circle, its cost and which card it is by its art; and the hand counter
(ticket 14 of phase 2)."""

import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from ranktracker.vision.art import ArtLibrary
from ranktracker.vision.hand import HandReader


def card_png(seed: int) -> bytes:
    """A fake card image (530x687) whose art is random texture, as the site serves it."""
    rng = np.random.default_rng(seed)
    texture = cv2.resize(rng.integers(0, 255, (60, 48, 3), dtype=np.uint8), (530, 687), interpolation=cv2.INTER_CUBIC)
    return cv2.imencode(".png", texture)[1].tobytes()


GREEN = (40, 190, 60)
"""BGR of a cost circle's fill."""
GOLD = (60, 170, 200)
"""BGR of its rim, which keeps it apart from the art around it."""


def hand_frame(cards: list[bytes], left: int = 1160, top: int = 930, diameter: int = 33, gap: int = 123) -> np.ndarray:
    """A frame with these cards in my hand, as in my turn: each card's image at the size
    the game shows it, overlapping the one before, and its cost circle at its top left."""
    frame = np.zeros((1080, 1920, 3), np.uint8)
    scale = diameter * 0.25 / 29
    for index, card in enumerate(cards):
        x = left + index * gap
        image = cv2.imdecode(np.frombuffer(card, np.uint8), cv2.IMREAD_COLOR)
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        x0, y0 = x - diameter // 5, top - diameter // 5
        height = min(image.shape[0], 1080 - y0)
        frame[y0 : y0 + height, x0 : x0 + image.shape[1]] = image[:height]
        radius = diameter // 2
        cv2.circle(frame, (x + radius, top + radius), radius + 3, GOLD, -1)
        cv2.circle(frame, (x + radius, top + radius), radius, GREEN, -1)
    return frame


def library_with(tmp_path, seeds: dict[str, int]) -> ArtLibrary:
    library = ArtLibrary(tmp_path)
    for image_hash, seed in seeds.items():
        library.store(image_hash, card_png(seed))
    return library


def test_the_cards_in_my_hand_are_found_left_to_right_and_named_by_their_art(tmp_path):
    library = library_with(tmp_path, {"a": 1, "b": 2, "c": 3})
    reader = HandReader(library)

    hand = reader.read(hand_frame([card_png(2), card_png(1), card_png(2)]), [{10: "a", 20: "b", 30: "c"}])

    assert [card.card_id for card in hand.cards] == [20, 10, 20]
    assert [card.doubtful for card in hand.cards] == [False, False, False]


def noisy_card_png(seed: int, noise_seed: int) -> bytes:
    """The card of `seed` with a little noise: another card whose art is almost the same."""
    image = cv2.imdecode(np.frombuffer(card_png(seed), np.uint8), cv2.IMREAD_COLOR).astype(np.int16)
    image += np.random.default_rng(noise_seed).integers(-25, 25, image.shape, dtype=np.int16)
    return cv2.imencode(".png", np.clip(image, 0, 255).astype(np.uint8))[1].tobytes()


def test_a_card_not_clearly_one_candidate_is_the_likeliest_and_doubtful(tmp_path):
    library = ArtLibrary(tmp_path)
    library.store("original", card_png(2))
    library.store("lookalike", noisy_card_png(2, 7))
    reader = HandReader(library)

    hand = reader.read(hand_frame([card_png(2)]), [{10: "lookalike", 20: "original"}])

    assert [(card.card_id, card.doubtful) for card in hand.cards] == [(20, True)]


def test_a_card_unlike_every_candidate_is_not_named(tmp_path):
    library = library_with(tmp_path, {"a": 1, "b": 2})
    reader = HandReader(library)

    hand = reader.read(hand_frame([card_png(1), card_png(5)]), [{10: "a", 20: "b"}])

    assert [(card.card_id, card.doubtful) for card in hand.cards] == [(10, False), (None, False)]


def test_a_card_not_among_the_first_candidates_is_looked_for_in_the_next(tmp_path):
    library = library_with(tmp_path, {"a": 1, "b": 2})
    reader = HandReader(library)

    hand = reader.read(hand_frame([card_png(2)]), [{10: "a"}, {10: "a", 20: "b"}])

    assert [(card.card_id, card.doubtful) for card in hand.cards] == [(20, False)]


ART_DIR = Path(os.environ.get("RANKTRACKER_CARD_ART", Path(__file__).resolve().parents[1] / "card_art"))
HAND_FRAMES = Path(
    os.environ.get("RANKTRACKER_SAMPLE_HAND", Path(__file__).resolve().parents[2] / "samples" / "fixtures" / "mano")
)
"""Real frames (ignored by Git), saved with the G key of live."""

GILNELISE, LA_TENAZ, ODIN = 10304120, 10303110, 10204110
TITIRITERO, DEVOTO = 10172120, 10371110
"""My hand in those frames: a Shadowcraft (7) list of 2026-12-09."""
REAL_HANDS = {
    "mi-turno_2347_02m33.jpg": (5, [(3, GILNELISE), (7, ODIN), (4, DEVOTO), (7, ODIN), (4, DEVOTO)]),
    "turno-rival_2350_05m16.jpg": (6, [(7, ODIN), (4, DEVOTO), (7, ODIN), (4, DEVOTO), (3, LA_TENAZ), (2, TITIRITERO)]),
}


@pytest.mark.skipif(not (ART_DIR.is_dir() and HAND_FRAMES.is_dir()), reason="needs the card art and the real frames")
@pytest.mark.parametrize("name", sorted(REAL_HANDS))
def test_real_hands_are_read_with_their_costs_and_the_counter(name):
    from ranktracker.vision.scan import catalog_cards

    cards = {card.card_id: card for card in catalog_cards()}
    # My list's classes and the neutrals: the hand is looked for among many more cards than it holds.
    candidates = {card_id: card.card_image_hash for card_id, card in cards.items() if card.class_id in (0, 7) and card.card_image_hash}
    frame = cv2.imdecode(np.fromfile(HAND_FRAMES / name, dtype=np.uint8), cv2.IMREAD_COLOR)

    hand = HandReader(ArtLibrary(ART_DIR)).read(frame, [candidates])

    count, expected = REAL_HANDS[name]
    assert hand.count == count
    assert [(card.cost, card.card_id, card.doubtful) for card in hand.cards] == [(cost, card_id, False) for cost, card_id in expected]


def a_card(card_id, class_id, related=(), card_type=1):
    from ranktracker.latam import Card

    return Card(card_id, card_id, f"c{card_id}", 2, 2, 2, class_id, card_type, 1, 1, False, True, f"h{card_id}", f"e{card_id}", related_card_ids=related)


def test_a_hand_is_looked_for_in_my_list_and_what_its_cards_make_then_in_its_classes_and_neutrals():
    from ranktracker.vision.hand import hand_tiers

    cards = [
        a_card(1, 3, related=(2,)),  # in my list; makes the spell 2
        a_card(2, 3, card_type=4),
        a_card(3, 3, card_type=2),  # an amulet of my class
        a_card(4, 0),
        a_card(5, 6),
        a_card(6, 3),  # played, though not in my list (another list's card)
    ]

    tiers = hand_tiers([1, 1], [6], cards)

    assert [sorted(tier) for tier in tiers] == [[1, 2, 6], [1, 2, 3, 4, 6]]
    assert tiers[0][2] == "h2"


def test_without_a_list_my_hand_is_looked_for_among_every_card():
    from ranktracker.vision.hand import hand_tiers

    tiers = hand_tiers([], [], [a_card(1, 3), a_card(4, 0, card_type=4)])

    assert [sorted(tier) for tier in tiers] == [[1, 4]]
