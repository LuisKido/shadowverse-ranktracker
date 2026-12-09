"""Seams: a mulligan frame -> the card names in its two rows; the frames read during the
mulligan -> the opening hand, what was returned, and the replacements.

Real frames live in samples/fixtures/mulligan/*.png (ignored by Git). Those tests need
Windows OCR with Spanish installed and are skipped otherwise."""

import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from ranktracker.vision.cards import CardNameMatcher, MatchedCard
from ranktracker.vision.mulligan import MulliganReader, MulliganSnapshot, build_dealt, build_mulligan, mulligan_problem

MULLIGAN_DIR = Path(
    os.environ.get("RANKTRACKER_SAMPLE_MULLIGAN", Path(__file__).resolve().parents[2] / "samples" / "fixtures" / "mulligan")
)


def card(card_id: int, name: str) -> MatchedCard:
    return MatchedCard(card_id=card_id, name=name, score=100.0)


MAJESTY = card(1, "Majestad de Coronacero")
AMALIA = card(2, "Amalia, Paladina Aceroluz")
PHILDAU = card(3, "Phildau, Guardia Leonino")
MAGA = card(4, "Maga Luminosa")
APOLLO = card(5, "Apolo, Emisario del Cielo")
ZIRCONIA = card(6, "Zirconia, Guardia Coronacero")
_ = None


def snap(second, keep, change=(_, _, _, _), choosing=True) -> MulliganSnapshot:
    return MulliganSnapshot(second=second, choosing=choosing, keep=tuple(keep), change=tuple(change))


def summary(mulligan):
    return (
        [(entry.name, kept) for entry, kept in mulligan.opening_hand],
        [entry.name for entry in mulligan.replacements],
    )


def test_cards_dragged_to_change_are_returned_and_their_replacements_follow():
    mulligan = build_mulligan([
        snap(14.0, [MAJESTY, AMALIA, PHILDAU, MAGA]),
        snap(15.0, [MAJESTY, _, PHILDAU, MAGA], [_, AMALIA, _, _]),
        snap(16.0, [MAJESTY, _, PHILDAU, _], [_, AMALIA, _, MAGA]),
        snap(16.5, [MAJESTY, _, PHILDAU, _], choosing=False),
        snap(17.5, [MAJESTY, APOLLO, PHILDAU, ZIRCONIA], choosing=False),
        snap(19.0, [MAJESTY, APOLLO, PHILDAU, ZIRCONIA], choosing=False),
    ])

    assert summary(mulligan) == (
        [(MAJESTY.name, True), (AMALIA.name, False), (PHILDAU.name, True), (MAGA.name, False)],
        [APOLLO.name, ZIRCONIA.name],
    )


def test_the_cards_dealt_are_known_while_choosing_wherever_they_were_dragged():
    dealt = build_dealt([
        snap(14.0, [MAJESTY, AMALIA, _, MAGA]),
        snap(15.0, [MAJESTY, _, PHILDAU, MAGA], [_, AMALIA, _, _]),
    ])

    assert [entry.name for entry in dealt] == [MAJESTY.name, AMALIA.name, PHILDAU.name, MAGA.name]


def test_the_cards_dealt_are_unknown_until_all_four_are_read():
    assert build_dealt([snap(14.0, [MAJESTY, AMALIA, _, MAGA])]) is None
    assert build_dealt([snap(14.0, [MAJESTY, AMALIA, PHILDAU, MAGA], choosing=False)]) is None


def test_keeping_the_whole_hand_has_no_replacements():
    mulligan = build_mulligan([
        snap(1.0, [MAJESTY, AMALIA, PHILDAU, MAGA]),
        snap(2.0, [MAJESTY, AMALIA, PHILDAU, MAGA], choosing=False),
    ])

    assert summary(mulligan) == ([(c.name, True) for c in (MAJESTY, AMALIA, PHILDAU, MAGA)], [])


def test_a_replacement_can_be_another_copy_of_the_returned_card():
    mulligan = build_mulligan([
        snap(1.0, [MAJESTY, AMALIA, PHILDAU, MAGA]),
        snap(2.0, [MAJESTY, AMALIA, _, MAGA], [_, _, PHILDAU, _]),
        snap(3.0, [MAJESTY, AMALIA, PHILDAU, MAGA], choosing=False),
    ])

    assert summary(mulligan) == (
        [(MAJESTY.name, True), (AMALIA.name, True), (PHILDAU.name, False), (MAGA.name, True)],
        [PHILDAU.name],
    )


def test_a_card_dragged_back_down_is_kept_and_one_mid_drag_is_ignored():
    mulligan = build_mulligan([
        snap(1.0, [MAJESTY, AMALIA, PHILDAU, MAGA]),
        snap(2.0, [MAJESTY, _, PHILDAU, MAGA], [_, AMALIA, _, _]),
        snap(3.0, [MAJESTY, _, PHILDAU, MAGA]),  # on its way back down: unreadable
        snap(4.0, [MAJESTY, AMALIA, PHILDAU, MAGA]),
        snap(5.0, [MAJESTY, AMALIA, PHILDAU, MAGA], choosing=False),
    ])

    assert summary(mulligan)[0] == [(c.name, True) for c in (MAJESTY, AMALIA, PHILDAU, MAGA)]


def test_an_unread_card_or_replacement_leaves_no_mulligan():
    """Better nothing than a wrong mulligan: it stays for the review."""
    unread_card = [snap(1.0, [MAJESTY, _, PHILDAU, MAGA]), snap(2.0, [MAJESTY, _, PHILDAU, MAGA], choosing=False)]
    unseen_replacement = [
        snap(1.0, [MAJESTY, _, PHILDAU, MAGA], [_, AMALIA, _, _]),
        snap(2.0, [MAJESTY, _, PHILDAU, MAGA], choosing=False),
    ]

    assert build_mulligan(unread_card) is None
    assert build_mulligan(unseen_replacement) is None
    assert build_mulligan([]) is None


def test_it_says_what_it_could_not_read_when_there_is_no_mulligan():
    unread_card = [snap(1.0, [MAJESTY, _, PHILDAU, MAGA]), snap(2.0, [MAJESTY, _, PHILDAU, MAGA], choosing=False)]
    unseen_replacement = [
        snap(1.0, [MAJESTY, AMALIA, PHILDAU, MAGA]),
        snap(1.5, [MAJESTY, _, PHILDAU, MAGA], [_, AMALIA, _, _]),
        snap(2.0, [MAJESTY, _, PHILDAU, MAGA], choosing=False),
    ]

    assert mulligan_problem([]) == "no vi la pantalla para elegirlo"
    assert mulligan_problem(unread_card) == "no leí la Carta 2 de la Mano inicial"
    assert mulligan_problem(unseen_replacement) == f"no alcancé a leer el Reemplazo de {AMALIA.name} (Carta 2)"
    assert mulligan_problem(unseen_replacement[:2] + [snap(3.0, [MAJESTY, APOLLO, PHILDAU, MAGA], choosing=False)]) is None


LABELED = {
    # Short recording: Amalia and Maga go up to "CAMBIAR"; Apolo and Zirconia replace them.
    "v1_14_00": (["Majestad de Coronacero", "Amalia, Paladina Aceroluz", "Phildau, Guardia Leonino", "Maga Luminosa"], [_, _, _, _]),
    "v1_16_00": (["Majestad de Coronacero", _, "Phildau, Guardia Leonino", _], [_, "Amalia, Paladina Aceroluz", _, "Maga Luminosa"]),
    "v1_16_50": (["Majestad de Coronacero", _, "Phildau, Guardia Leonino", _], [_, _, _, _]),
    "v1_19_00": (["Majestad de Coronacero", "Apolo, Emisario del Cielo", "Phildau, Guardia Leonino", "Zirconia, Guardia Coronacero"], [_, _, _, _]),
    # Long recording: Olivia is mid-drag at 3634; Olivia and Escudo go up; Noah and Trueno replace them.
    "v2_3634_0": ([_, "Orchis, Corazón Capturado", "Titiritero Enamorado", "Escudo Marioneta"], [_, _, _, _]),
    "v2_3636_0": ([_, "Orchis, Corazón Capturado", "Titiritero Enamorado", _], ["Olivia, Ángel Oscuro Heroico", _, _, "Escudo Marioneta"]),
    "v2_3638_5": ([_, "Orchis, Corazón Capturado", "Titiritero Enamorado", _], [_, _, _, _]),
    "v2_3639_5": (["Noah, Hilo de la Muerte", "Orchis, Corazón Capturado", "Titiritero Enamorado", "Trueno Divino"], [_, _, _, _]),
}


@pytest.fixture(scope="module")
def real_reader() -> MulliganReader:
    from ranktracker.vision.ocr import OcrUnavailable, WindowsOcr
    from ranktracker.vision.scan import catalog_cards

    try:
        ocr = WindowsOcr()
    except OcrUnavailable as error:
        pytest.skip(str(error))
    cards = catalog_cards()
    if not cards:
        pytest.skip("empty local catalog")
    return MulliganReader(ocr, CardNameMatcher({c.card_id: c.name for c in cards}))


@pytest.mark.skipif(not MULLIGAN_DIR.is_dir(), reason=f"no mulligan frames in {MULLIGAN_DIR}")
@pytest.mark.parametrize("stem", sorted(LABELED))
def test_real_mulligan_frames_show_the_labeled_rows(real_reader, stem):
    path = MULLIGAN_DIR / f"{stem}.png"
    if not path.exists():
        pytest.skip(f"missing {path}")
    frame = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)

    keep, change = real_reader.read(frame)

    names = lambda row: [entry.name if entry else None for entry in row]
    assert (names(keep), names(change)) == LABELED[stem]
