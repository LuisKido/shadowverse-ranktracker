"""Seam 1: a card with Fusion that live sees enlarged (ticket 15 of phase 2).

The game shows a card with Fusion enlarged when the Fusion is used, without playing it.
A follower that was played enters the field: the play waits a few seconds for the field
live reads, and is a Fusion when the follower does not show up. An amulet or a spell
cannot be checked that way yet, so it stays doubtful. A Fusion is not a play: it does
not count anywhere."""

import pytest

from ranktracker.fusion import FUSION_WINDOW_SECONDS
from tests.test_opponent_stats_api import DRAGONCRAFT, opponent_cards

ARTEFACTO = 90072110  # Artefacto Atacante: a follower with Fusion, cost 3
ENGRANAJE = 90071210  # Engranaje de Ambición: an amulet with Fusion, cost 1


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def client(make_client, clock):
    client = make_client(clock=clock)
    client.post("/api/catalog/sync")
    return client


def start(client, deck_list_id):
    match = client.post("/api/matches", json={"deck_list_id": deck_list_id, "turn_order": "first", "detected": True}).json()
    for _ in range(4):  # my turn 3: three play points
        match = client.post(f"/api/matches/{match['id']}/turns/next").json()
    assert match["current_turn"] == {"player": "me", "number": 3}
    return match


def field(me=(), opponent=()):
    follower = lambda name: {"name": name, "attack": 3, "defense": 3}
    return {"opponent_leader": 20, "my_leader": 20, "opponent": [follower(name) for name in opponent], "me": [follower(name) for name in me]}


def put_field(client, me=(), opponent=()):
    assert client.put("/api/live/field", json=field(me, opponent)).status_code == 200


def seen(client, match, card_id):
    """What live's recorder posts for a card it saw enlarged."""
    response = client.post(f"/api/matches/{match['id']}/events", json={"card_id": card_id, "kind": "card_play", "seen": True})
    assert response.status_code == 201, response.json()
    return response.json()["match"]["events"][-1]


def event(client, match, event_id):
    current = client.get("/api/matches/current").json()
    return next(entry for entry in current["events"] if entry["id"] == event_id)


def test_a_follower_with_fusion_that_enters_the_field_was_played(client, deck_list_id, clock):
    match = start(client, deck_list_id)
    put_field(client, me=["Espadachín Veloz"])
    played = seen(client, match, ARTEFACTO)
    assert played["fusion"] == "pending"
    assert "Fusión" in played["doubt"]  # waiting: it does not count yet

    clock.now += 2
    put_field(client, me=["Espadachín Veloz", "Artefacto Atacante"])

    resolved = event(client, match, played["id"])
    assert (resolved["fusion"], resolved["doubt"]) == (None, None)


def test_a_follower_with_fusion_that_never_enters_the_field_used_its_fusion(client, deck_list_id, clock):
    match = start(client, deck_list_id)
    put_field(client, me=["Espadachín Veloz"])
    played = seen(client, match, ARTEFACTO)

    clock.now += FUSION_WINDOW_SECONDS + 1
    put_field(client, me=["Espadachín Veloz"])

    resolved = event(client, match, played["id"])
    assert resolved["fusion"] == "fusion"
    assert resolved["doubt"] is not None  # it does not count as a play


def test_the_window_also_closes_when_the_board_is_looked_at(client, deck_list_id, clock):
    match = start(client, deck_list_id)
    put_field(client, me=[])
    played = seen(client, match, ARTEFACTO)
    clock.now += 2
    put_field(client, me=[])  # read after the card was seen, without it

    clock.now += FUSION_WINDOW_SECONDS
    client.get("/api/live/board")  # the app polls it every 2 s

    assert event(client, match, played["id"])["fusion"] == "fusion"


def test_without_a_field_read_after_the_card_was_seen_it_cannot_be_told(client, deck_list_id, clock):
    match = start(client, deck_list_id)
    put_field(client, me=[])
    played = seen(client, match, ARTEFACTO)

    clock.now += FUSION_WINDOW_SECONDS + 1  # live stopped reading the field
    client.get("/api/live/board")

    assert event(client, match, played["id"])["fusion"] == "unconfirmed"


def test_a_follower_already_on_the_field_does_not_confirm_another_play_of_it(client, deck_list_id, clock):
    match = start(client, deck_list_id)
    put_field(client, me=["Artefacto Atacante"])
    played = seen(client, match, ARTEFACTO)

    clock.now += FUSION_WINDOW_SECONDS + 1
    put_field(client, me=["Artefacto Atacante"])

    assert event(client, match, played["id"])["fusion"] == "fusion"


def test_with_my_side_full_a_follower_cannot_be_played_so_it_was_a_fusion(client, deck_list_id):
    match = start(client, deck_list_id)
    put_field(client, me=["Espadachín Veloz"] * 5)

    assert seen(client, match, ARTEFACTO)["fusion"] == "fusion"


def test_without_the_field_it_cannot_be_told_and_stays_doubtful(client, deck_list_id):
    match = start(client, deck_list_id)

    played = seen(client, match, ARTEFACTO)

    assert played["fusion"] == "unconfirmed"
    assert played["doubt"] is not None


def test_an_amulet_with_fusion_stays_doubtful(client, deck_list_id):
    match = start(client, deck_list_id)
    put_field(client, me=[])

    played = seen(client, match, ENGRANAJE)

    assert played["fusion"] == "unconfirmed"
    assert played["doubt"] is not None


def test_a_play_recorded_by_hand_is_a_play(client, deck_list_id):
    match = start(client, deck_list_id)
    put_field(client, me=[])

    response = client.post(f"/api/matches/{match['id']}/events", json={"card_id": ARTEFACTO, "kind": "card_play"})

    played = response.json()["match"]["events"][-1]
    assert (played["fusion"], played["doubt"]) == (None, None)


def test_the_opponents_fusion_is_checked_on_their_side(client, deck_list_id, clock):
    match = start(client, deck_list_id)
    client.post(f"/api/matches/{match['id']}/turns/next")  # their turn 3
    put_field(client, me=["Artefacto Atacante"])
    played = seen(client, match, ARTEFACTO)

    clock.now += 2
    put_field(client, me=["Artefacto Atacante"], opponent=["Artefacto Atacante"])

    assert event(client, match, played["id"])["fusion"] is None


def test_a_fusion_does_not_count_in_the_statistics(client, deck_list_id, clock):
    match = start(client, deck_list_id)
    client.post(f"/api/matches/{match['id']}/turns/next")  # their turn 3
    put_field(client)
    seen(client, match, ARTEFACTO)
    clock.now += FUSION_WINDOW_SECONDS + 1
    put_field(client)
    closed = client.post(
        f"/api/matches/{match['id']}/close", json={"result": "win", "opponent_class_id": DRAGONCRAFT, "record_status": "complete"}
    )
    assert closed.status_code == 200, closed.json()

    assert ARTEFACTO not in [card["base_card_id"] for card in opponent_cards(client)[DRAGONCRAFT]["cards"]]


def test_a_pending_play_left_when_the_match_closes_stays_doubtful(client, deck_list_id):
    match = start(client, deck_list_id)
    put_field(client)
    played = seen(client, match, ARTEFACTO)

    client.post(f"/api/matches/{match['id']}/close", json={"result": "win", "opponent_class_id": DRAGONCRAFT, "record_status": "complete"})

    closed = client.get(f"/api/matches/{match['id']}").json()
    assert next(entry for entry in closed["events"] if entry["id"] == played["id"])["fusion"] == "unconfirmed"
