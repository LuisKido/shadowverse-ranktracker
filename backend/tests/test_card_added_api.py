"""A card that reaches my hand by an effect (ticket 09 of phase 2): recorded in the turn
it happened, whoever's turn that was, and never mistaken for a card play."""

from tests.matches import start_match

PHILDAU = 10103110  # a follower in the Swordcraft list
OTOHIME_FAN = 10143210  # Dragoncraft: not in my list


def add(client, match, card_id, turn=None):
    body = {"card_id": card_id, "kind": "card_added"} | ({"turn": turn} if turn else {})
    return client.post(f"/api/matches/{match['id']}/events", json=body)


def test_a_card_added_to_my_hand_is_recorded_in_the_current_turn(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = add(client, match, PHILDAU)

    assert response.status_code == 201
    [event] = response.json()["match"]["events"]
    assert (event["player"], event["turn_number"], event["kind"]) == ("me", 1, "card_added")


def test_a_card_added_during_the_opponents_turn_keeps_that_turn(client, deck_list_id):
    """E.g. a Last Words of mine when the opponent destroys my follower."""
    match = start_match(client, deck_list_id, turn_order="second")

    response = add(client, match, PHILDAU)

    [event] = response.json()["match"]["events"]
    assert (event["player"], event["kind"]) == ("opponent", "card_added")


def test_a_card_added_from_outside_my_list_does_not_warn(client, deck_list_id):
    """Effects can put any card in my hand: it is not a mistake."""
    match = start_match(client, deck_list_id)

    response = add(client, match, OTOHIME_FAN)

    assert response.json()["warnings"] == []


def test_cards_added_to_my_hand_do_not_count_as_plays_in_the_card_stats(client, deck_list_id):
    match = start_match(client, deck_list_id)
    add(client, match, PHILDAU)
    client.post(f"/api/matches/{match['id']}/close", json={"result": "win", "opponent_class_id": 4})

    stats = client.get("/api/stats/cards").json()

    [phildau] = [card for card in stats["cards"] if card["base_card_id"] == PHILDAU]
    assert (phildau["played"]["n"], phildau["not_played"]["n"], phildau["by_turn"]) == (0, 1, [])


def test_a_card_added_to_the_opponents_hand_is_recorded_apart_without_warnings(client, deck_list_id):
    """Their generated cards (Esqueleto, Alas del Deseo): in the turn it happened."""
    match = start_match(client, deck_list_id, turn_order="second")

    response = client.post(
        f"/api/matches/{match['id']}/events", json={"card_id": OTOHIME_FAN, "kind": "opponent_card_added"}
    )

    assert response.status_code == 201
    assert response.json()["warnings"] == []
    [event] = response.json()["match"]["events"]
    assert (event["player"], event["kind"]) == ("opponent", "opponent_card_added")
