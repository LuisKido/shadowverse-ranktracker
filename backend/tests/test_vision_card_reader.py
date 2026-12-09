"""Seam: a frame -> the card shown enlarged in it, if any.

Real frames live in samples/fixtures/cards/<card name>/*.png, or in _ninguna/ when no
card is being played (ignored by Git). They need Windows OCR with Spanish installed;
the tests are skipped otherwise."""

import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from ranktracker.vision.card_reader import PLAY_REGION, TARGET_NAME_REGION, CardPlayReader
from ranktracker.vision.cards import CardNameMatcher
from ranktracker.vision.ocr import OcrLine

CARDS_DIR = Path(
    os.environ.get("RANKTRACKER_SAMPLE_CARDS", Path(__file__).resolve().parents[2] / "samples" / "fixtures" / "cards")
)
LABELED = sorted(CARDS_DIR.glob("*/*.png")) if CARDS_DIR.is_dir() else []
ADDED_DIR = CARDS_DIR.parent / "added"
"""samples/fixtures/added/<card name>/*.png: a card on its way to my hand."""
ADDED = sorted(ADDED_DIR.glob("*/*.png")) if ADDED_DIR.is_dir() else []
NO_CARD = "_ninguna"
CATALOG = {
    10031310: "Premonición",
    10032120: "Destructor Ardiente",
    10131310: "Arcoíris Radiante",
    10102110: "Apolo, Emisario del Cielo",
    10101110: "Zirconia, Guardia Coronacero",
    10101120: "Majestad de Coronacero",
    10101130: "Maga Luminosa",
    10101140: "Leah, Ángel de las Campanas",
    10001120: "Phildau, Guardia Leonino",
    10223120: "Prim, Picnic de la Princesa",
    90023110: "Nonia, Sirvienta Sigilosa",
    10004110: "Odin, Destino Crepuscular",
    10123120: "Valse, Francotirador Silencioso",
}
GENERATED = {90023110}  # Nonia, added to the hand by Prim


def line(text: str, x: int = 300, y: int = 200, width: int = 300, height: int = 28) -> OcrLine:
    """A line in reference (1920x1080) pixels, relative to the play region."""
    return OcrLine(text=text, x=x, y=y, width=width, height=height)


class FakeOcr:
    """Returns the given lines, scaled to the size of the image it is asked to read: the
    play region (at any scale) or, given `panel_lines`, the target panel's name line."""

    def __init__(self, lines: list[OcrLine], panel_lines: list[OcrLine] | None = None) -> None:
        self.lines = lines
        self.panel_lines = panel_lines or []
        self.images: list[np.ndarray] = []

    def read_lines(self, image_bgr: np.ndarray) -> list[OcrLine]:
        self.images.append(image_bgr)
        px0, py0, px1, py1 = TARGET_NAME_REGION
        if image_bgr.shape[:2] == (py1 - py0, px1 - px0):
            return self.panel_lines
        x0, y0, x1, _ = PLAY_REGION
        scale = image_bgr.shape[1] / (x1 - x0)
        return [
            OcrLine(l.text, round(l.x * scale), round(l.y * scale), round(l.width * scale), round(l.height * scale))
            for l in self.lines
        ]


def test_the_best_matching_line_in_the_play_region_is_the_card():
    ocr = FakeOcr([line("20"), line("Apolo, Emisario del Ciel"), line("TU TURNO")])
    reader = CardPlayReader(ocr, CardNameMatcher(CATALOG))

    card = reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8))

    assert card.name == "Apolo, Emisario del Cielo"
    assert len(ocr.images) == 1  # found at the first scale


def test_the_region_is_read_again_at_full_size_when_no_card_is_found():
    ocr = FakeOcr([line("20")])
    reader = CardPlayReader(ocr, CardNameMatcher(CATALOG))

    assert reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8)) is None
    x0, y0, x1, y1 = PLAY_REGION
    assert [image.shape[:2] for image in ocr.images[:2]] == [
        (round((y1 - y0) * 0.7), round((x1 - x0) * 0.7)),
        (y1 - y0, x1 - x0),
    ]


def test_frames_of_another_resolution_are_read_in_the_same_region():
    ocr = FakeOcr([])
    reader = CardPlayReader(ocr, CardNameMatcher(CATALOG))

    assert reader.read(np.zeros((720, 1280, 3), dtype=np.uint8)) is None
    x0, y0, x1, y1 = PLAY_REGION
    assert ocr.images[1].shape[:2] == (y1 - y0, x1 - x0)
    px0, py0, px1, py1 = TARGET_NAME_REGION
    assert ocr.images[2].shape[:2] == (py1 - py0, px1 - px0)


def test_a_line_cut_by_the_edge_of_the_region_is_ignored():
    """The card detail panel (top left) and big entrance animations stick out of the region."""
    x0, _, x1, _ = PLAY_REGION
    ocr = FakeOcr([line("Caballero.", x=0), line("Premonición", x=x1 - x0 - 200, width=200)])
    reader = CardPlayReader(ocr, CardNameMatcher(CATALOG | {10001210: "Caballero"}))

    assert reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8)) is None


def test_small_text_is_ignored():
    """A card dragged from the hand shows its name in small print before it is played."""
    ocr = FakeOcr([line("Majestad de Coronacero", height=14)])
    reader = CardPlayReader(ocr, CardNameMatcher(CATALOG))

    assert reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8)) is None


def test_a_card_added_to_the_hand_is_not_a_play():
    """A card added to the hand by an effect (Prim adds a Nonia) shows its name to the
    right of and below the centre, on its way to the hand; a played card is centred."""
    x0, y0, _, _ = PLAY_REGION
    # Seen at x=1173, cut by the edge of the region; live it was read whole, a bit further in.
    added = line("Nonia, Sirvienta Sigilosa", x=1100 - x0, y=470 - y0, width=180, height=31)
    ocr = FakeOcr([added])
    reader = CardPlayReader(ocr, CardNameMatcher(CATALOG | {90023110: "Nonia, Sirvienta Sigilosa"}))

    assert reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8)) is None


def test_a_card_still_zooming_in_near_the_centre_is_a_play():
    """While it zooms in, a played card's name is a bit lower and to the right of where it settles."""
    x0, y0, _, _ = PLAY_REGION
    zooming = line("Prim, Picnic de la Princesa", x=935 - x0, y=338 - y0, width=249, height=39)
    reader = CardPlayReader(FakeOcr([zooming]), CardNameMatcher(CATALOG | {10223120: "Prim, Picnic de la Princesa"}))

    assert reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8)).name == "Prim, Picnic de la Princesa"


def test_a_generated_card_off_centre_is_on_its_way_to_the_opponents_hand():
    """Prim adds a Nonia to the opponent's hand: it flies up and left, past the centre."""
    x0, y0, _, _ = PLAY_REGION
    added = line("Nonia, Sirvienta Sigilosa", x=616 - x0, y=216 - y0, width=300, height=40)
    matcher = CardNameMatcher(CATALOG | {90023110: "Nonia, Sirvienta Sigilosa"})
    reader = CardPlayReader(FakeOcr([added]), matcher, generated={90023110})

    assert reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8)) is None


def test_a_generated_card_below_where_plays_settle_is_on_its_way_to_my_hand():
    """Live, Prim's Nonia shows up centred but lower and smaller, glowing, before it
    flies to my hand (in a replay it shows up down-right instead)."""
    x0, y0, _, _ = PLAY_REGION
    added = line("Nonia, Sirvienta Sigilosa", x=979 - 120 - x0, y=321 - y0, width=240, height=24)
    matcher = CardNameMatcher(CATALOG | {90023110: "Nonia, Sirvienta Sigilosa"})
    reader = CardPlayReader(FakeOcr([added]), matcher, generated={90023110})

    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    assert reader.read(frame) is None
    sighting = reader.see(frame)
    assert (sighting.play, sighting.added.name) == (None, "Nonia, Sirvienta Sigilosa")


def test_a_card_of_my_deck_on_its_way_to_my_hand_is_added_not_played():
    """Effects also put cards of the deck in my hand: centred, low and in small print."""
    x0, y0, _, _ = PLAY_REGION
    added = line("Maga Luminosa", x=985 - 100 - x0, y=321 - y0, width=200, height=24)
    reader = CardPlayReader(FakeOcr([added]), CardNameMatcher(CATALOG))

    sighting = reader.see(np.zeros((1080, 1920, 3), dtype=np.uint8))

    assert (sighting.play, sighting.added.name) == (None, "Maga Luminosa")


def test_a_card_on_its_way_to_the_opponents_hand_is_not_added_to_mine():
    """Only my hand counts (Luis, 2026-12-09): the opponent's flies up and left."""
    x0, y0, _, _ = PLAY_REGION
    added = line("Nonia, Sirvienta Sigilosa", x=616 - x0, y=216 - y0, width=300, height=40)
    matcher = CardNameMatcher(CATALOG | {90023110: "Nonia, Sirvienta Sigilosa"})
    reader = CardPlayReader(FakeOcr([added]), matcher, generated={90023110})

    assert reader.see(np.zeros((1080, 1920, 3), dtype=np.uint8)).added is None


def test_a_played_card_still_zooming_in_is_not_added_to_the_hand():
    """While zooming in, a played card is low too, but in large print."""
    x0, y0, _, _ = PLAY_REGION
    zooming = line("Prim, Picnic de la Princesa", x=935 - x0, y=338 - y0, width=249, height=39)
    reader = CardPlayReader(FakeOcr([zooming]), CardNameMatcher(CATALOG | {10223120: "Prim, Picnic de la Princesa"}))

    sighting = reader.see(np.zeros((1080, 1920, 3), dtype=np.uint8))

    assert (sighting.play.name, sighting.added) == ("Prim, Picnic de la Princesa", None)


def test_a_generated_card_played_from_the_hand_settles_in_the_centre():
    x0, y0, _, _ = PLAY_REGION
    played = line("Nonia, Sirvienta Sigilosa", x=827 - x0, y=237 - y0, width=314, height=30)
    matcher = CardNameMatcher(CATALOG | {90023110: "Nonia, Sirvienta Sigilosa"})
    reader = CardPlayReader(FakeOcr([played]), matcher, generated={90023110})

    assert reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8)).name == "Nonia, Sirvienta Sigilosa"


def test_a_card_of_the_deck_with_a_big_entrance_off_centre_is_still_a_play():
    """Some cards (Destructor Ardiente) make a big entrance left of the centre."""
    x0, y0, _, _ = PLAY_REGION
    entrance = line("Destructor Ardiente", x=650 - x0, y=151 - y0, width=294, height=51)
    reader = CardPlayReader(FakeOcr([entrance]), CardNameMatcher(CATALOG), generated={90023110})

    assert reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8)).name == "Destructor Ardiente"


def test_a_card_choosing_its_target_is_read_from_the_left_panel():
    """A card whose Fanfare asks for a target (Odin) is not enlarged in the centre: while
    its target is chosen, it waits on the left with its name in a panel below it."""
    odin = OcrLine("Odin, Destino Crepuscular", x=19, y=18, width=356, height=32)
    reader = CardPlayReader(FakeOcr([], panel_lines=[odin]), CardNameMatcher(CATALOG))

    assert reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8)).name == "Odin, Destino Crepuscular"


def test_a_name_without_descenders_in_the_target_panel_is_read_too():
    """Live (2026-12-09), Valse's name was read 24 px tall: Odin's is taller only
    because of the "p". The panel's name sits higher than the effect log's."""
    valse = OcrLine("Valse, Francotirador Silencioso", x=17, y=20, width=350, height=24)
    reader = CardPlayReader(FakeOcr([], panel_lines=[valse]), CardNameMatcher(CATALOG))

    assert reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8)).name == "Valse, Francotirador Silencioso"


def test_the_smaller_names_of_the_effect_log_are_not_a_target_panel():
    """The effect log on the left also shows card names there, in smaller print."""
    effect = OcrLine("Maga Luminosa", x=31, y=40, width=280, height=24)
    reader = CardPlayReader(FakeOcr([], panel_lines=[effect]), CardNameMatcher(CATALOG))

    assert reader.read(np.zeros((1080, 1920, 3), dtype=np.uint8)) is None


@pytest.fixture(scope="module")
def real_reader() -> CardPlayReader:
    from ranktracker.vision.ocr import OcrUnavailable, WindowsOcr

    try:
        ocr = WindowsOcr()
    except OcrUnavailable as error:
        pytest.skip(str(error))
    return CardPlayReader(ocr, CardNameMatcher(CATALOG), generated=GENERATED)


@pytest.mark.skipif(not LABELED, reason=f"no labeled card frames in {CARDS_DIR}")
@pytest.mark.parametrize("path", LABELED, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_real_frames_show_the_labeled_card(real_reader, path):
    card = real_reader.read(cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR))

    expected = None if path.parent.name == NO_CARD else path.parent.name
    assert (card.name if card else None) == expected


@pytest.mark.skipif(not ADDED, reason=f"no frames of cards added to the hand in {ADDED_DIR}")
@pytest.mark.parametrize("path", ADDED, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_real_frames_show_the_card_added_to_my_hand(real_reader, path):
    sighting = real_reader.see(cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR))

    assert sighting.play is None
    assert (sighting.added.name if sighting.added else None) == path.parent.name
