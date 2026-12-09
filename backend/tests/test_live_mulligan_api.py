"""Seam 1: the mulligan being chosen, as live reports it, with the statistics of each
card dealt for going first and second (ticket 10 of phase 2)."""

import pytest

from ranktracker.live_mulligan import LIVE_MULLIGAN_SECONDS, LiveMulligan
from tests.fakes.latam import SWORDCRAFT_LINK
from tests.matches import start_match
from tests.test_mulligan_stats_api import ALBERT, AMALIA, COCHERA, LANCERA, PHILDAU, ZIRCONIA, counts, mulligan_match

MAY = 10012110  # Forestcraft: not in the list


@pytest.fixture
def client(make_client):
    client = make_client()
    client.post("/api/catalog/sync")
    return client


def deal(client, deck_list_id, cards):
    return client.put("/api/live/mulligan", json={"deck_list_id": deck_list_id, "cards": cards})


def live_mulligan(client):
    response = client.get("/api/live/mulligan")
    assert response.status_code == 200, response.json()
    return response.json()


def test_there_is_no_mulligan_until_live_reports_one(client):
    assert live_mulligan(client) is None


def test_each_card_dealt_comes_with_its_statistics_going_first_and_second(client, deck_list_id):
    hand = [(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)]
    mulligan_match(client, deck_list_id, "win", hand, turn_order="first")
    mulligan_match(client, deck_list_id, "loss", hand, turn_order="second")
    mulligan_match(client, deck_list_id, "loss", hand, turn_order="second")

    assert deal(client, deck_list_id, [PHILDAU, ZIRCONIA, AMALIA, PHILDAU]).status_code == 200
    shown = live_mulligan(client)

    assert shown["deck_list_id"] == deck_list_id
    assert shown["deck_name"] == "Swordcraft Imperial"
    assert [card["card_id"] for card in shown["cards"]] == [PHILDAU, ZIRCONIA, AMALIA, PHILDAU]
    phildau = shown["cards"][0]
    assert phildau["name"] == "Phildau, Guardia Leonino"
    assert counts(phildau["first"]["in_hand"]) == (1, 1)
    assert counts(phildau["second"]["in_hand"]) == (2, 0)
    zirconia = shown["cards"][1]  # never in a hand yet
    assert (zirconia["first"], zirconia["second"]) == (None, None)


def test_the_mulligan_is_over_once_the_match_starts(client, deck_list_id):
    deal(client, deck_list_id, [PHILDAU, ZIRCONIA, AMALIA, COCHERA])

    start_match(client, deck_list_id)

    assert live_mulligan(client) is None


@pytest.mark.parametrize(
    ("cards", "code"),
    [
        ([PHILDAU, ZIRCONIA, AMALIA], "inconsistent_mulligan"),
        ([PHILDAU, ZIRCONIA, AMALIA, MAY], "card_not_in_deck_list"),
    ],
    ids=["three-cards", "card-of-another-class"],
)
def test_a_hand_that_cannot_be_the_opening_hand_is_rejected(client, deck_list_id, cards, code):
    response = deal(client, deck_list_id, cards)

    assert response.status_code == 422
    assert response.json()["code"] == code
    assert live_mulligan(client) is None


def test_a_mulligan_nobody_finished_expires():
    now = [100.0]
    live = LiveMulligan(clock=lambda: now[0])
    live.set(1, [PHILDAU, ZIRCONIA, AMALIA, COCHERA])

    now[0] += LIVE_MULLIGAN_SECONDS - 1
    assert live.current() == (1, [PHILDAU, ZIRCONIA, AMALIA, COCHERA])
    now[0] += 2
    assert live.current() is None


def test_keep_or_return_is_suggested_only_on_a_notable_difference(client, deck_list_id):
    rest = [(COCHERA, True), (LANCERA, True), (ZIRCONIA, True)]
    for result in ["win"] * 14 + ["loss"] * 6:
        mulligan_match(client, deck_list_id, result, [(PHILDAU, True), *rest])
    for result in ["win"] * 6 + ["loss"] * 14:
        mulligan_match(client, deck_list_id, result, [(AMALIA, True), *rest])
    mulligan_match(client, deck_list_id, "loss", [(ALBERT, True), *rest])

    deal(client, deck_list_id, [PHILDAU, AMALIA, COCHERA, ALBERT])
    first = [card["first"]["suggestion"] for card in live_mulligan(client)["cards"]]

    # Phildau 70 % and Amalia 30 % over 20 matches, against 49 % for the deck; Cochera is
    # in every hand; Albert was in one.
    assert first == ["keep", "return", "no_difference", "few_data"]


def test_the_cards_count_every_deck_of_mine_that_carries_them(client, deck_list_id):
    """A new version of a deck starts with no matches: the card's history with the
    earlier versions still says how hands with it went."""
    hand = [(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)]
    mulligan_match(client, deck_list_id, "win", hand, turn_order="first")
    second_version = client.post("/api/decks", json={"name": "Imperial(2)", "link": SWORDCRAFT_LINK})
    assert second_version.status_code in (200, 201), second_version.json()

    deal(client, second_version.json()["current_list"]["id"], [PHILDAU, ZIRCONIA, AMALIA, COCHERA])
    shown = live_mulligan(client)

    assert shown["deck_name"] == "Imperial(2)"
    assert counts(shown["cards"][0]["first"]["in_hand"]) == (1, 1)


def test_with_few_matches_the_suggestion_only_leans(client, deck_list_id):
    for _ in range(5):
        mulligan_match(client, deck_list_id, "win", [(PHILDAU, True), (COCHERA, True), (LANCERA, True), (ZIRCONIA, True)])
    for _ in range(4):
        mulligan_match(client, deck_list_id, "loss", [(AMALIA, True), (COCHERA, True), (LANCERA, True), (ZIRCONIA, True)])
    mulligan_match(client, deck_list_id, "loss", [(AMALIA, True), (ALBERT, True), (LANCERA, True), (ZIRCONIA, True)])

    deal(client, deck_list_id, [PHILDAU, AMALIA, COCHERA, ALBERT])
    first = [card["first"]["suggestion"] for card in live_mulligan(client)["cards"]]

    # Against 50 % for the deck: Phildau 5 of 5, adjusted 67 %; Amalia 0 of 5, adjusted
    # 33 %; Cochera 5 of 9, adjusted 53 %; Albert 0 of 1, adjusted 45 %.
    assert first == ["lean_keep", "lean_return", "few_data", "few_data"]
