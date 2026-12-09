"""Seam 1: a card cannot be played for more than the play points of its turn: the turn
number, up to 10, plus the extra PP of the player going second. The game also shows a
card enlarged when it is not played (Sinciro, when its Fusion is used), and the
detector reads that as a play. Such a play carries a doubt and counts nowhere."""

import pytest

from tests.test_card_stats_api import AMALIA, card_stats, play
from tests.test_opponent_stats_api import DRAGONCRAFT, opponent_cards, rival

ZAHAR = 10143130  # Dragoncraft, cost 6
AMALIA_COST = 8


@pytest.fixture
def client(make_client):
    client = make_client()
    client.post("/api/catalog/sync")
    return client


def test_a_card_played_for_more_than_my_play_points_does_not_count_in_card_stats(client, deck_list_id):
    play(client, deck_list_id, "win", [(AMALIA_COST - 1, AMALIA)])  # going first: 7 PP
    play(client, deck_list_id, "loss", [(AMALIA_COST - 1, AMALIA)], turn_order="second")  # 7 PP + the extra one
    play(client, deck_list_id, "win", [(AMALIA_COST, AMALIA)])

    amalia = card_stats(client)[AMALIA]

    assert (amalia["played"]["n"], amalia["played"]["wins"]) == (2, 1)
    assert sorted((turn["turn_number"], turn["n"]) for turn in amalia["by_turn"]) == [(7, 1), (8, 1)]


def test_an_opponents_card_played_for_more_than_their_play_points_does_not_count(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(5, ZAHAR)])  # I go first: they go second, 5 PP + 1
    rival(client, deck_list_id, "loss", plays=[(4, ZAHAR)])

    cards = {card["base_card_id"]: card for card in opponent_cards(client)[DRAGONCRAFT]["cards"]}

    assert [(turn["turn_number"], turn["n"]) for turn in cards[ZAHAR]["by_turn"]] == [(5, 1)]


def test_a_play_i_could_not_pay_shows_with_a_doubt(client, deck_list_id):
    match = client.post("/api/matches", json={"deck_list_id": deck_list_id, "turn_order": "first"}).json()
    client.post(f"/api/matches/{match['id']}/turns/next")
    client.post(f"/api/matches/{match['id']}/turns/next")  # my turn 2
    recorded = client.post(f"/api/matches/{match['id']}/events", json={"card_id": AMALIA, "kind": "card_play"}).json()

    event = recorded["match"]["events"][0]

    assert event["doubt"] == (
        "Amalia, Paladina Aceroluz cuesta 8 y en tu Turno 2 tienes como mucho 2 PP: "
        "pudo ser una Fusión u otro efecto que la muestra en grande. Si no la jugaste, quítala con ✕."
    )
    assert [warning["code"] for warning in recorded["warnings"]] == ["costs_more_than_play_points"]
