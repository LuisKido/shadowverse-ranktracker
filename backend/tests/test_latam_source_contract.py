"""Contract every LatamSource implementation must honour.

Expected values come from the spec and the recorded LatAm responses,
so the fake and the real client are held to the same behaviour.
"""

import httpx2
import pytest

from ranktracker.latam import Card, InvalidDeckHash, LatamSiteClient
from tests.fakes.latam import SWORDCRAFT_HASH, FakeLatamSource, recorded_site_transport


def site_client_over_recorded_responses():
    return LatamSiteClient(httpx2.Client(transport=recorded_site_transport()))


@pytest.fixture(
    params=[FakeLatamSource, site_client_over_recorded_responses],
    ids=["fake", "site-client"],
)
def source(request):
    return request.param()


def test_fetch_cards_returns_every_card_exactly_once(source):
    cards = source.fetch_cards()

    assert len(cards) == 241
    assert len({card.card_id for card in cards}) == 241


def test_fetch_cards_describes_each_card_in_spanish(source):
    cards = {card.card_id: card for card in source.fetch_cards()}

    assert cards[10012110] == Card(
        card_id=10012110,
        base_card_id=10012110,
        name="May, Elfa Viajera",
        cost=1,
        atk=1,
        life=1,
        class_id=1,
        type=1,
        card_set_id=10000,
        rarity=2,
        is_token=False,
        is_include_rotation=True,
        card_image_hash="2f00d8105d2c420db469b7aece9627dc",
        evo_card_image_hash="15d8f2dcc0c9408bac9099886cb0ec59",
        skill_text=(
            "<b><color=Keyword>Aparición</color></b>: <b><color=Keyword>Combo</color> (3)</b>: "
            "Selecciona un combatiente enemigo del campo para infligirle 3 de daño."
        ),
    )
    assert cards[90011310] == Card(
        card_id=90011310,
        base_card_id=90011310,
        name="Tesoro del Bosque",
        cost=0,
        atk=0,
        life=0,
        class_id=1,
        type=4,
        card_set_id=90000,
        rarity=1,
        is_token=True,
        is_include_rotation=False,
        card_image_hash="29363ee5f306471a917b84d1563823c6",
        evo_card_image_hash=None,  # an amulet does not evolve
        skill_text="Restaura 1 de defensa a tu líder.",
    )


def test_fetch_cards_tells_the_cards_each_card_generates(source):
    cards = {card.card_id: card for card in source.fetch_cards()}

    assert cards[10173210].related_card_ids == (90071210, 90072110, 90073110, 90073120, 90073130, 90074110)  # Cañón Antiguo
    assert cards[90011310].related_card_ids == ()


def test_fetch_cards_includes_generated_cards(source):
    tokens = [card for card in source.fetch_cards() if card.is_token]

    assert len(tokens) == 43
    assert {card.card_set_id for card in tokens} == {90000}


def test_decode_deck_returns_class_format_and_copies(source):
    deck = source.decode_deck(SWORDCRAFT_HASH)

    assert deck.class_id == 2
    assert deck.battle_format == 2
    assert sum(deck.copies.values()) == 40
    assert deck.copies[10103110] == 2  # Phildau, Guardia Leonino
    assert deck.copies[10123140] == 3  # Amalia, Paladina Aceroluz


def test_decode_deck_rejects_a_hash_that_is_not_a_valid_deck(source):
    with pytest.raises(InvalidDeckHash):
        source.decode_deck("2.2.not-a-deck")
