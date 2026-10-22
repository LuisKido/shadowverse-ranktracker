from datetime import UTC, datetime

from tests.matches import start_match

PHILDAU = 10103110  # a follower in the Swordcraft list
OTOHIME_FAN = 10143210  # Dragoncraft


def record(client, match, card_id, kind):
    return client.post(f"/api/matches/{match['id']}/events", json={"card_id": card_id, "kind": kind})


def test_i_can_evolve_a_follower_and_the_event_keeps_its_time(client, deck_list_id):
    match = start_match(client, deck_list_id)
    before = datetime.now(UTC)

    response = record(client, match, PHILDAU, "evolve")

    assert response.status_code == 201
    [event] = response.json()["match"]["events"]
    assert (event["player"], event["kind"], event["card_id"]) == ("me", "evolve", PHILDAU)
    assert before <= datetime.fromisoformat(event["recorded_at"]) <= datetime.now(UTC)


def test_the_opponent_can_super_evolve(client, deck_list_id):
    match = start_match(client, deck_list_id, turn_order="second")

    response = record(client, match, OTOHIME_FAN, "super_evolve")

    [event] = response.json()["match"]["events"]
    assert (event["player"], event["kind"]) == ("opponent", "super_evolve")


def test_events_are_card_plays_unless_said_otherwise(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = client.post(f"/api/matches/{match['id']}/events", json={"card_id": PHILDAU})

    assert response.json()["match"]["events"][0]["kind"] == "card_play"


def test_an_unknown_event_kind_is_rejected(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = record(client, match, PHILDAU, "transform")

    assert response.status_code == 422


def test_game_rules_are_not_enforced_so_cards_that_bend_them_can_be_recorded(client, deck_list_id):
    """Evolving on turn 1 and more than twice per match is impossible in a plain
    game, but some cards allow it, so the app records whatever happened."""
    match = start_match(client, deck_list_id)

    responses = [record(client, match, PHILDAU, kind) for kind in ["evolve"] * 3 + ["super_evolve"] * 3]

    assert [response.status_code for response in responses] == [201] * 6
    assert len(client.get("/api/matches/current").json()["events"]) == 6


def test_undo_removes_an_evolution_like_any_other_event(client, deck_list_id):
    match = start_match(client, deck_list_id)
    record(client, match, PHILDAU, "card_play")
    record(client, match, PHILDAU, "evolve")

    response = client.delete(f"/api/matches/{match['id']}/events/last")

    assert [event["kind"] for event in response.json()["events"]] == ["card_play"]
