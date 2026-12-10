"""Attacks and destroyed followers (ticket 28 of phase 2): who attacked whom, and which
followers were destroyed and by whom, as events of the turn they happened in."""

from tests.matches import start_match

PHILDAU = 10103110  # a follower in the Swordcraft list
OTOHIME_FAN = 10143210  # Dragoncraft: not in my list


def post(client, match, body):
    return client.post(f"/api/matches/{match['id']}/events", json=body)


def test_an_attack_on_a_follower_is_recorded_with_its_target(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = post(client, match, {"card_id": PHILDAU, "kind": "attack", "other_card_id": OTOHIME_FAN})

    assert response.status_code == 201
    assert response.json()["warnings"] == []
    [event] = response.json()["match"]["events"]
    assert (event["player"], event["kind"], event["card_id"]) == ("me", "attack", PHILDAU)
    assert (event["other_card_id"], event["at_leader"]) == (OTOHIME_FAN, False)
    assert event["other_card_name"]


def test_an_attack_on_the_leader_has_no_target_card(client, deck_list_id):
    match = start_match(client, deck_list_id, turn_order="second")

    response = post(client, match, {"card_id": OTOHIME_FAN, "kind": "attack", "at_leader": True})

    [event] = response.json()["match"]["events"]
    assert (event["player"], event["other_card_id"], event["other_card_name"], event["at_leader"]) == ("opponent", None, None, True)


def test_an_attack_needs_exactly_one_target(client, deck_list_id):
    match = start_match(client, deck_list_id)

    assert post(client, match, {"card_id": PHILDAU, "kind": "attack"}).status_code == 422
    assert post(client, match, {"card_id": PHILDAU, "kind": "attack", "other_card_id": OTOHIME_FAN, "at_leader": True}).status_code == 422
    assert post(client, match, {"card_id": PHILDAU, "kind": "card_play", "at_leader": True}).status_code == 422


def test_a_destroyed_follower_is_recorded_with_what_destroyed_it_if_known(client, deck_list_id):
    match = start_match(client, deck_list_id)

    post(client, match, {"card_id": OTOHIME_FAN, "kind": "opponent_destroyed", "other_card_id": PHILDAU})
    response = post(client, match, {"card_id": PHILDAU, "kind": "destroyed"})

    events = response.json()["match"]["events"]
    assert [(event["kind"], event["card_id"], event["other_card_id"]) for event in events] == [
        ("opponent_destroyed", OTOHIME_FAN, PHILDAU),
        ("destroyed", PHILDAU, None),
    ]


def test_attacks_and_destroyed_followers_are_not_card_plays(client, deck_list_id):
    match = start_match(client, deck_list_id)
    post(client, match, {"card_id": PHILDAU, "kind": "attack", "at_leader": True})
    post(client, match, {"card_id": PHILDAU, "kind": "destroyed"})
    client.post(f"/api/matches/{match['id']}/close", json={"result": "win", "opponent_class_id": 4})

    stats = client.get("/api/stats/cards").json()

    [phildau] = [card for card in stats["cards"] if card["base_card_id"] == PHILDAU]
    assert (phildau["played"]["n"], phildau["by_turn"]) == (0, [])


def test_a_combat_event_can_be_taken_back(client, deck_list_id):
    match = start_match(client, deck_list_id)
    [event] = post(client, match, {"card_id": PHILDAU, "kind": "attack", "at_leader": True}).json()["match"]["events"]

    response = client.delete(f"/api/matches/{match['id']}/events/{event['id']}")

    assert response.json()["events"] == []
