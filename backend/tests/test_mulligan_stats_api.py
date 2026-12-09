"""Seam 1: mulligan statistics built from matches recorded through the HTTP API (ticket 12).

The unit is the match-card: a card dealt twice in the same opening hand counts once, and
it counts as kept if either copy was kept. The hand after the mulligan is the kept cards
plus the replacements, and its winrate is compared with the deck's, as Tieralis does."""

import pytest

from tests.matches import start_match

# Cards in the Swordcraft list.
PHILDAU = 10103110
AMALIA = 10123140
COCHERA = 10022110
LANCERA = 10122130
ALBERT = 10124110
ZIRCONIA = 10123130
DRAGONCRAFT = 4


@pytest.fixture
def client(make_client):
    client = make_client()
    client.post("/api/catalog/sync")
    return client


def mulligan_match(client, deck_list_id, result, opening_hand, replacements=(), turn_order="first", record_status="complete"):
    """opening_hand: (card_id, kept) for the 4 cards dealt."""
    match = start_match(client, deck_list_id, turn_order)
    body = {
        "opening_hand": [{"card_id": card_id, "kept": kept} for card_id, kept in opening_hand],
        "replacements": list(replacements),
    }
    assert client.put(f"/api/matches/{match['id']}/mulligan", json=body).status_code == 200
    if result is not None:
        close(client, match, result, record_status)
    return match


def close(client, match, result, record_status="complete"):
    closed = client.post(
        f"/api/matches/{match['id']}/close",
        json={"result": result, "opponent_class_id": DRAGONCRAFT, "record_status": record_status},
    )
    assert closed.status_code == 200, closed.json()


def mulligan_stats(client, **params):
    response = client.get("/api/stats/mulligan", params=params)
    assert response.status_code == 200, response.json()
    report = response.json()
    return report, {card["base_card_id"]: card for card in report["cards"]}


def counts(group):
    return (group["n"], group["wins"])


def three_matches(client, deck_list_id):
    mulligan_match(client, deck_list_id, "win", [(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, False)], [ALBERT])
    mulligan_match(client, deck_list_id, "loss", [(PHILDAU, False), (AMALIA, True), (COCHERA, True), (LANCERA, True)], [ZIRCONIA])
    mulligan_match(client, deck_list_id, "win", [(PHILDAU, True), (AMALIA, False), (COCHERA, True), (LANCERA, True)], [ALBERT])


def test_each_card_dealt_shows_how_often_it_is_kept_and_the_winrate_kept_and_returned(client, deck_list_id):
    three_matches(client, deck_list_id)

    _, by_card = mulligan_stats(client)

    phildau = by_card[PHILDAU]
    assert phildau["name"] == "Phildau, Guardia Leonino"
    assert (phildau["dealt"], phildau["kept"]) == (3, 2)
    assert phildau["keep_rate"] == pytest.approx(2 / 3)
    assert counts(phildau["kept_winrate"]) == (2, 2)
    assert counts(phildau["returned_winrate"]) == (1, 0)
    assert counts(by_card[AMALIA]["kept_winrate"]) == (2, 1)
    assert counts(by_card[AMALIA]["returned_winrate"]) == (1, 1)


def test_the_hand_after_the_mulligan_holds_the_kept_cards_and_the_replacements(client, deck_list_id):
    three_matches(client, deck_list_id)

    _, by_card = mulligan_stats(client)

    albert = by_card[ALBERT]  # never dealt, drawn twice when returning a card
    assert (albert["dealt"], albert["keep_rate"]) == (0, None)
    assert counts(albert["in_hand"]) == (2, 2)
    assert counts(albert["not_in_hand"]) == (1, 0)
    lancera = by_card[LANCERA]  # returned in the first match
    assert counts(lancera["in_hand"]) == (2, 1)
    assert counts(lancera["not_in_hand"]) == (1, 1)


def test_two_copies_dealt_count_once_and_keeping_either_counts_as_kept(client, deck_list_id):
    mulligan_match(client, deck_list_id, "win", [(PHILDAU, True), (PHILDAU, False), (AMALIA, True), (COCHERA, True)], [LANCERA])

    _, by_card = mulligan_stats(client)

    phildau = by_card[PHILDAU]
    assert (phildau["dealt"], phildau["kept"]) == (1, 1)
    assert counts(phildau["in_hand"]) == (1, 1)
    assert counts(phildau["returned_winrate"]) == (0, 0)


def test_only_closed_complete_matches_with_a_mulligan_count(client, deck_list_id):
    hand = [(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)]
    mulligan_match(client, deck_list_id, "win", hand)
    mulligan_match(client, deck_list_id, "loss", hand, record_status="incomplete")
    close(client, start_match(client, deck_list_id), "loss")  # no mulligan recorded
    mulligan_match(client, deck_list_id, None, hand)  # still being played

    report, by_card = mulligan_stats(client)

    assert counts(report["matches"]) == (1, 1)
    assert by_card[PHILDAU]["dealt"] == 1
    assert counts(by_card[PHILDAU]["deck"]) == (1, 1)


def test_the_filters_of_every_statistic_apply(client, deck_list_id):
    hand = [(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)]
    mulligan_match(client, deck_list_id, "win", hand, turn_order="first")
    mulligan_match(client, deck_list_id, "loss", hand, turn_order="second")

    report, by_card = mulligan_stats(client, turn_order="second")

    assert counts(report["matches"]) == (1, 0)
    assert counts(by_card[PHILDAU]["kept_winrate"]) == (1, 0)


def test_the_winrate_with_the_card_in_hand_is_compared_with_the_decks(client, deck_list_id):
    with_phildau = [(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)]
    without = [(ZIRCONIA, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)]
    for result in ["win"] * 14 + ["loss"] * 6:
        mulligan_match(client, deck_list_id, result, with_phildau)
    for result in ["win"] * 2 + ["loss"] * 8:
        mulligan_match(client, deck_list_id, result, without)

    _, by_card = mulligan_stats(client)

    phildau = by_card[PHILDAU]  # 70 % in hand, against 53 % for the deck, over 20 matches
    assert counts(phildau["in_hand"]) == (20, 14)
    assert counts(phildau["deck"]) == (30, 16)
    assert (phildau["vs_deck"], phildau["notable"]) == ("above", True)
    assert phildau["adjusted"] == pytest.approx((14 + 10 * 16 / 30) / (20 + 10))
    zirconia = by_card[ZIRCONIA]  # 20 %, but only 10 matches
    assert (zirconia["vs_deck"], zirconia["notable"]) == ("below", False)
    amalia = by_card[AMALIA]  # in every hand: it is the deck
    assert (amalia["vs_deck"], amalia["notable"]) == ("even", False)
