"""Seam: my hand as live reads it on the screen (ticket 14 of phase 2) -> the live board
shows it instead of the one deduced, my deck and the PP plan count it, and the hand at
the start of each of my turns is kept in the match."""

import math

import pytest

from tests.test_live_board_api import board, client, deck_card, list_copies, mulligan, my_event, next_turn, start  # noqa: F401
from tests.test_mulligan_stats_api import ALBERT, COCHERA, LANCERA, PHILDAU, ZIRCONIA

AMALIA = 10123140  # costs 8
VALSE = 10123120  # costs 3


def read(card_id, cost, doubtful=False):
    return {"card_id": card_id, "cost": cost, "doubtful": doubtful}


def show_hand(client, cards, count=None, my_turn=True):
    body = {"count": len(cards) if count is None else count, "my_turn": my_turn, "cards": cards}
    response = client.put("/api/live/hand", json=body)
    assert response.status_code == 200, response.json()


def my_turn_2(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)  # their turn 1
    next_turn(client, match)  # my turn 2
    return match


def test_my_hand_read_on_the_screen_replaces_the_one_deduced(client, deck_list_id):
    my_turn_2(client, deck_list_id)
    show_hand(
        client,
        [read(LANCERA, 2), read(PHILDAU, 2), read(PHILDAU, 2), read(ZIRCONIA, 4, doubtful=True), read(None, 3)],
        count=6,  # one more than the circles found: not even seen
    )

    mine = board(client)["mine"]

    assert mine["hand_read"] is True
    assert [(card["base_card_id"], card["copies"], card["doubtful"]) for card in mine["hand"]] == [
        (LANCERA, 1, False),
        (PHILDAU, 2, False),
        (ZIRCONIA, 1, True),
    ]
    assert mine["unread"] == [3, None]


def chance_in_hand(unseen, copies, unknown):
    return 1 - math.comb(unseen - copies, unknown) / math.comb(unseen, unknown)


def test_my_deck_is_my_list_minus_what_i_played_and_the_hand_read(client, deck_list_id):
    match = my_turn_2(client, deck_list_id)
    my_event(client, match, COCHERA, "card_play")
    show_hand(client, [read(LANCERA, 2), read(PHILDAU, 2), read(PHILDAU, 2), read(ALBERT, 5), read(None, 3)])
    copies = list_copies(match)
    total = sum(copies.values())

    mine = board(client)["mine"]
    deck = mine["deck"]

    assert (deck["unknown_in_hand"], deck["in_deck"]) == (1, total - 1 - 4 - 1)  # Cochera played, 4 read, 1 unread
    assert deck_card(deck, PHILDAU) is None  # both copies in my hand
    assert deck_card(deck, LANCERA)["copies_left"] == copies[LANCERA] - 1
    assert deck_card(deck, COCHERA)["copies_left"] == copies[COCHERA] - 1
    unseen = total - 1 - 4
    valse = deck_card(deck, VALSE)
    assert valse["hand_chance"] == pytest.approx(chance_in_hand(unseen, copies[VALSE], 1))
    # What I may hold is only what the unread card may be.
    assert {card["base_card_id"] for card in mine["playable"]} & {PHILDAU, LANCERA, ALBERT} == set()
    assert all(card["hand_chance"] == pytest.approx(chance_in_hand(unseen, copies[card["base_card_id"]] - (card["base_card_id"] == COCHERA), 1)) for card in mine["playable"])


def test_with_my_whole_hand_read_i_hold_nothing_else(client, deck_list_id):
    my_turn_2(client, deck_list_id)
    show_hand(client, [read(LANCERA, 2), read(PHILDAU, 2), read(COCHERA, 2), read(ALBERT, 5), read(VALSE, 3)])

    mine = board(client)["mine"]

    assert (mine["deck"]["unknown_in_hand"], mine["playable"], mine["unread"]) == (0, [], [])


def test_a_cost_shown_reduced_is_what_my_hand_and_pp_plan_use(client, deck_list_id):
    my_turn_2(client, deck_list_id)  # 2 PP, no history: the plan goes by cost
    show_hand(client, [read(AMALIA, 2), read(ALBERT, None)])  # Amalia costs 8; Albert's cost unread: 5

    mine = board(client)["mine"]

    assert [(card["base_card_id"], card["cost"]) for card in mine["hand"]] == [(AMALIA, 2), (ALBERT, 5)]
    assert mine["plans_source"] == "cost"
    assert [card["base_card_id"] for card in mine["plans"][0]["cards"]] == [AMALIA]


def test_the_hand_read_stays_until_the_match_closes_and_says_how_old_it_is(make_client, deck_list_id):
    now = [100.0]
    client = make_client(clock=lambda: now[0])
    client.post("/api/catalog/sync")
    show_hand(client, [read(PHILDAU, 2)])  # live may read it just before the match exists
    match = start(client, deck_list_id)
    now[0] += 12

    mine = board(client)["mine"]
    assert (mine["hand_read"], mine["hand_age_seconds"]) == (True, 12.0)

    client.post(f"/api/matches/{match['id']}/close", json={"result": "win", "opponent_class_id": 4, "record_status": "complete"})
    start(client, deck_list_id)
    mine = board(client)["mine"]
    assert (mine["hand_read"], mine["hand_age_seconds"]) == (False, None)  # the last match's hand does not carry over


def hands_of(client, match):
    response = client.get(f"/api/matches/{match['id']}")
    assert response.status_code == 200, response.json()
    return response.json()["hands"]


def test_my_hand_at_the_start_of_my_turn_is_kept_in_the_match(client, deck_list_id):
    match = my_turn_2(client, deck_list_id)
    show_hand(client, [read(PHILDAU, 2), read(ZIRCONIA, 4, doubtful=True), read(None, 3)], count=4)

    assert hands_of(client, match) == [
        {
            "turn_number": 2,
            "count": 4,
            "cards": [
                {"card_id": PHILDAU, "card_name": "Phildau, Guardia Leonino", "cost": 2, "doubtful": False},
                {"card_id": ZIRCONIA, "card_name": "Zirconia, Guardia Coronacero", "cost": 4, "doubtful": True},
                {"card_id": None, "card_name": None, "cost": 3, "doubtful": False},
            ],
        }
    ]


def test_the_kept_hand_is_the_fullest_one_read_before_my_first_play_of_the_turn(client, deck_list_id):
    match = my_turn_2(client, deck_list_id)
    show_hand(client, [read(PHILDAU, 2)])  # before the card drawn reached my hand
    show_hand(client, [read(PHILDAU, 2), read(VALSE, 3)])
    show_hand(client, [read(VALSE, 3)])  # Phildau on its way to the field
    my_event(client, match, PHILDAU, "card_play")
    show_hand(client, [read(VALSE, 3), read(ALBERT, 5)])  # an effect gave me Albert

    assert [[card["card_id"] for card in hand["cards"]] for hand in hands_of(client, match)] == [[PHILDAU, VALSE]]


def test_a_hand_read_in_the_opponents_turn_is_not_kept(client, deck_list_id):
    match = my_turn_2(client, deck_list_id)
    next_turn(client, match)  # their turn 2
    show_hand(client, [read(PHILDAU, 2)], my_turn=False)
    show_hand(client, [read(PHILDAU, 2)])  # live still saw my turn; the app has moved on

    assert hands_of(client, match) == []
    next_turn(client, match)  # my turn 3
    show_hand(client, [read(PHILDAU, 2), read(VALSE, 3)])
    assert [hand["turn_number"] for hand in hands_of(client, match)] == [3]
