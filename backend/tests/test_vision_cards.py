"""Seam: lines read by OCR -> a card of the catalog (a closed list of names)."""

import pytest

from ranktracker.vision.cards import CardNameMatcher

CATALOG = {
    10031310: "Premonición",
    10032120: "Destructor Ardiente",
    10131310: "Arcoíris Radiante",
    10102110: "Apolo, Emisario del Cielo",
    10001110: "Peleador Indomable",
    10101110: "Zirconia, Guardia Coronacero",
    10101120: "Majestad de Coronacero",
    10001210: "Caballero",
    10001220: "Caballero de Acero",
}


@pytest.fixture
def matcher() -> CardNameMatcher:
    return CardNameMatcher(CATALOG)


@pytest.mark.parametrize(
    ("line", "card_id"),
    [
        ("Premonición", 10031310),
        ("Premonicion", 10031310),  # accent lost
        ("Apolo, Emisario del Ciel", 10102110),  # last letter cut
        ("Apolo, Emisaria del Cielo", 10102110),  # one wrong letter
        ("Zirconia. Guardia C.oronacero", 10101110),  # stray punctuation
        ("DESTRUCTOR ARDIENTE", 10032120),
        ("Caballero", 10001210),
        ("Caballero de Acero", 10001220),  # not mistaken for the shorter name
    ],
)
def test_a_line_close_to_a_card_name_identifies_the_card(matcher, line, card_id):
    assert matcher.match(line).card_id == card_id


@pytest.mark.parametrize("line", ["20", "1", "TU TURNO", "iVueIa libre!", "lano con", "Terminar turno", ""])
def test_lines_that_are_not_card_names_match_nothing(matcher, line):
    assert matcher.match(line) is None


def test_the_best_of_several_lines_wins(matcher):
    best = matcher.best(["20", "Premonici", "Arcoíris Radiante"])

    assert best.card_id == 10131310
    assert best.name == "Arcoíris Radiante"


def test_no_line_matching_gives_nothing(matcher):
    assert matcher.best(["20", "1"]) is None


# Families of near-identical names (Herederos del Presagio) and tokens told apart by a
# Greek letter.
SIBLINGS = {
    1: "Congregante de la Destrucción",
    2: "Congregante del Desdén",
    3: "Congregante del Lazo",
    4: "Congregante del Reposo",
    5: "Suplicante del Reposo",
    6: "Suplicante del Desdén",
    11: "Artefacto Ominoso α",
    12: "Artefacto Ominoso β",
    13: "Artefacto Ominoso γ",
    14: "Artefacto Maestro Ω",
}


@pytest.mark.parametrize(
    "line",
    [
        "Congregante de la Dest",  # as close to "del Desdén" as to "de la Destrucción"
        "Congregante del",  # any of three
        "Artefacto Ominoso",  # any of three
    ],
)
def test_a_line_that_fits_two_cards_almost_equally_matches_nothing(line):
    """Better no card than the wrong one: a cut line from a card zooming in."""
    assert CardNameMatcher(SIBLINGS).match(line) is None


@pytest.mark.parametrize(
    ("line", "card_id"),
    [
        ("Congregante de la Destrucci", 1),
        ("Congregante del Lazo", 3),
        ("Suplicante del Rep", 5),
        ("Artefacto Ominoso a", 11),
        ("Artefacto Ominoso α", 11),
        ("Artefacto Ominoso B", 12),  # how OCR reads β
        ("Artefacto Ominoso ß", 12),
        ("Artefacto Ominoso y", 13),  # how OCR reads γ
        ("Artefacto Ominoso γ", 13),
        ("Artefacto Maestro O", 14),  # how OCR reads Ω
    ],
)
def test_a_line_clearly_closer_to_one_sibling_identifies_it(line, card_id):
    assert CardNameMatcher(SIBLINGS).match(line).card_id == card_id


def test_a_name_cut_short_that_begins_another_card_is_not_trusted():
    """Live (2026-12-09), my Devota de la Usurpación read cut as "Devota de la" was
    taken for the opponent's Devota del Lazo."""
    matcher = CardNameMatcher({10351110: "Devota del Lazo", 10321110: "Devota de la Usurpación"})

    assert matcher.match("Devota de la") is None
    assert matcher.match("Devota del Lazo").name == "Devota del Lazo"
    assert matcher.match("Devota de la Usurpacion").name == "Devota de la Usurpación"
