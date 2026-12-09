"""Seam 1: correcting a match in progress in any turn, as the detected match screen does."""

from tests.matches import start_match

PHILDAU = 10103110  # in the Swordcraft list
OTOHIME_FAN = 10143210  # Dragoncraft
MAY = 10012110  # Forestcraft, not in the Swordcraft list


def advance(client, match, times):
    for _ in range(times):
        match = client.post(f"/api/matches/{match['id']}/turns/next").json()
    return match


def events(match):
    return [(event["player"], event["turn_number"], event["card_id"], event["kind"]) for event in match["events"]]


def test_a_card_can_be_recorded_in_an_earlier_turn(client, deck_list_id):
    match = advance(client, start_match(client, deck_list_id), 2)  # now my turn 2

    response = client.post(
        f"/api/matches/{match['id']}/events", json={"card_id": PHILDAU, "turn": {"player": "me", "number": 1}}
    )

    assert response.status_code == 201
    assert events(response.json()["match"]) == [("me", 1, PHILDAU, "card_play")]
    assert response.json()["match"]["current_turn"] == {"player": "me", "number": 2}


def test_an_opponent_card_can_be_recorded_in_their_earlier_turn_with_its_kind(client, deck_list_id):
    match = advance(client, start_match(client, deck_list_id), 2)

    response = client.post(
        f"/api/matches/{match['id']}/events",
        json={"card_id": OTOHIME_FAN, "kind": "evolve", "turn": {"player": "opponent", "number": 1}},
    )

    assert events(response.json()["match"]) == [("opponent", 1, OTOHIME_FAN, "evolve")]


def test_warnings_are_about_the_player_of_the_chosen_turn(client, deck_list_id):
    match = advance(client, start_match(client, deck_list_id), 1)  # now the opponent's turn 1

    response = client.post(f"/api/matches/{match['id']}/events", json={"card_id": MAY, "turn": {"player": "me", "number": 1}})

    assert [warning["code"] for warning in response.json()["warnings"]] == ["card_not_in_deck_list"]


def test_a_turn_not_reached_yet_is_rejected(client, deck_list_id):
    match = start_match(client, deck_list_id)  # my turn 1

    response = client.post(
        f"/api/matches/{match['id']}/events", json={"card_id": OTOHIME_FAN, "turn": {"player": "opponent", "number": 1}}
    )

    assert response.status_code == 422
    assert response.json()["code"] == "turn_not_reached"


def test_any_recorded_event_can_be_removed(client, deck_list_id):
    match = start_match(client, deck_list_id)
    first = client.post(f"/api/matches/{match['id']}/events", json={"card_id": PHILDAU}).json()["match"]["events"][0]
    client.post(f"/api/matches/{match['id']}/events", json={"card_id": MAY})

    response = client.delete(f"/api/matches/{match['id']}/events/{first['id']}")

    assert response.status_code == 200
    assert events(response.json()) == [("me", 1, MAY, "card_play")]


def test_removing_an_event_of_another_match_is_not_found(client, deck_list_id):
    match = start_match(client, deck_list_id)
    event = client.post(f"/api/matches/{match['id']}/events", json={"card_id": PHILDAU}).json()["match"]["events"][0]

    response = client.delete(f"/api/matches/{match['id'] + 1}/events/{event['id']}")

    assert response.status_code == 404
