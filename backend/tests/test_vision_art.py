"""Seam: a follower on the field -> which card it is, by comparing its portrait with the
cards' art (ticket 09 of phase 2, part 1)."""

import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from ranktracker.vision.art import ArtLibrary, FollowerIdentifier, download_art
from ranktracker.vision.field import ROWS, FieldFollower, FieldReader


def card_png(seed: int) -> bytes:
    """A fake card image (530x687) whose art is random texture, as the site serves it."""
    rng = np.random.default_rng(seed)
    texture = cv2.resize(rng.integers(0, 255, (60, 48, 3), dtype=np.uint8), (530, 687), interpolation=cv2.INTER_CUBIC)
    return cv2.imencode(".png", texture)[1].tobytes()


def frame_showing(card: bytes, side: str = "me", left: int = 900) -> np.ndarray:
    """A frame with the card's art, zoomed in as the game crops it, above a follower's badges."""
    art = cv2.imdecode(np.frombuffer(card, np.uint8), cv2.IMREAD_COLOR)[150:450, 120:420]
    portrait = cv2.resize(art, (170, 170))
    frame = np.zeros((1080, 1920, 3), np.uint8)
    top = ROWS[side] - 160
    frame[top : top + 170, left + 15 : left + 185] = portrait
    return frame


def test_missing_art_is_downloaded_once_and_kept(tmp_path):
    library = ArtLibrary(tmp_path)
    fetched = []

    def fetch(image_hash):
        fetched.append(image_hash)
        return card_png(1)

    assert download_art(library, ["a", "b"], fetch) == 2
    assert download_art(library, ["a", "b", "c"], fetch) == 1
    assert fetched == ["a", "b", "c"]
    assert library.load("a") is not None


def test_a_follower_is_identified_by_its_portrait(tmp_path):
    library = ArtLibrary(tmp_path)
    for image_hash, seed in (("first", 1), ("second", 2), ("third", 3)):
        library.store(image_hash, card_png(seed))
    identifier = FollowerIdentifier(library)
    follower = FieldFollower(x=900, attack=2, defense=2)

    found = identifier.identify(
        frame_showing(card_png(2)), "me", follower, {10: ("first", None), 20: ("second", "third")}
    )

    assert (found.card_id, found.evolved) == (20, False)


def test_an_evolved_follower_shows_its_evolved_art(tmp_path):
    library = ArtLibrary(tmp_path)
    for image_hash, seed in (("base", 1), ("evolved", 2)):
        library.store(image_hash, card_png(seed))
    identifier = FollowerIdentifier(library)

    found = identifier.identify(
        frame_showing(card_png(2), side="opponent"), "opponent", FieldFollower(x=900, attack=4, defense=4), {20: ("base", "evolved")}
    )

    assert (found.card_id, found.evolved) == (20, True)


def test_a_portrait_unlike_every_candidate_is_not_identified(tmp_path):
    library = ArtLibrary(tmp_path)
    library.store("first", card_png(1))
    identifier = FollowerIdentifier(library)

    found = identifier.identify(frame_showing(card_png(5)), "me", FieldFollower(x=900, attack=1, defense=1), {10: ("first", None)})

    assert found is None


ART_DIR = Path(os.environ.get("RANKTRACKER_CARD_ART", Path(__file__).resolve().parents[1] / "card_art"))
LIVE_FRAME = Path(__file__).resolve().parents[2] / "samples" / "fixtures" / "campo" / "vivo_0912_08m20.png"


@pytest.mark.skipif(not (ART_DIR.is_dir() and LIVE_FRAME.is_file()), reason="needs the card art and the live frame")
def test_real_followers_are_named():
    from ranktracker.vision.art import candidates_from
    from ranktracker.vision.scan import catalog_cards

    cards = catalog_cards()
    frame = cv2.imdecode(np.fromfile(LIVE_FRAME, dtype=np.uint8), cv2.IMREAD_COLOR)
    field = FieldReader().read(frame)
    identifier = FollowerIdentifier(ArtLibrary(ART_DIR))
    names = {card.card_id: card.name for card in cards}
    # Opponent: Shadowcraft (5); me: Swordcraft (2); plus neutrals and generated cards.
    candidates = candidates_from(cards, class_ids={0, 2, 5})

    def named(side, followers):
        found = [identifier.identify(frame, side, follower, candidates) for follower in followers]
        return [(names[f.card_id], f.evolved) if f else None for f in found]

    # The second one glows under its Ward shield: unnamed rather than named wrong.
    assert named("opponent", field.opponent) == [
        ("Rulenye y Valnareik", False),
        None,
        ("Congregante del Lazo", False),
        ("Congregante del Lazo", False),
    ]
    assert named("me", field.me) == [("Zirconia, Guardia Coronacero", True), ("Caballero", False)]
