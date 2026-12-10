"""Seam 1: a match recorded by the screen detector (Phase 2) through the same API."""

from tests.matches import start_match


def test_a_manual_match_is_not_detected(client, deck_list_id):
    assert start_match(client, deck_list_id)["detected"] is False


def test_the_detector_starts_a_detected_match(client, deck_list_id):
    response = client.post("/api/matches", json={"deck_list_id": deck_list_id, "turn_order": "second", "detected": True})

    assert response.status_code == 201
    assert response.json()["detected"] is True
    assert client.get("/api/matches/current").json()["detected"] is True


def test_a_detected_match_can_close_without_the_opponent_class(client, deck_list_id):
    match = client.post("/api/matches", json={"deck_list_id": deck_list_id, "turn_order": "first", "detected": True}).json()

    response = client.post(f"/api/matches/{match['id']}/close", json={"result": "win", "record_status": "incomplete"})

    assert response.status_code == 200
    assert response.json()["opponent_class_id"] is None
    assert response.json()["record_status"] == "incomplete"


def test_a_manual_match_still_needs_the_opponent_class_to_close(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = client.post(f"/api/matches/{match['id']}/close", json={"result": "win"})

    assert response.status_code == 422
    assert response.json()["code"] == "opponent_class_required"


def test_a_detected_match_can_close_without_a_result(client, deck_list_id):
    match = client.post("/api/matches", json={"deck_list_id": deck_list_id, "turn_order": "first", "detected": True}).json()

    response = client.post(f"/api/matches/{match['id']}/close", json={"record_status": "incomplete"})

    assert response.status_code == 200
    assert response.json()["result"] is None


def test_a_manual_match_needs_a_result_to_close(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = client.post(f"/api/matches/{match['id']}/close", json={"opponent_class_id": 4})

    assert response.status_code == 422
    assert response.json()["code"] == "result_required"


def test_the_detector_starts_a_match_with_both_players_from_the_vs_screen(client, deck_list_id):
    """Ticket 32: the opponent's name and points, and mine, as the VS screen showed them."""
    body = {"deck_list_id": deck_list_id, "turn_order": "first", "detected": True, "opponent_name": "  Kennn ", "opponent_points": 8279, "my_points": 15911}

    match = client.post("/api/matches", json=body).json()

    assert (match["opponent_name"], match["opponent_points"], match["my_points"]) == ("Kennn", 8279, 15911)
    current = client.get("/api/matches/current").json()
    assert (current["opponent_name"], current["opponent_points"], current["my_points"]) == ("Kennn", 8279, 15911)


def test_without_the_vs_screen_the_players_are_unknown(client, deck_list_id):
    match = start_match(client, deck_list_id)

    assert (match["opponent_name"], match["opponent_points"], match["my_points"]) == (None, None, None)


def test_a_blank_opponent_name_is_unknown(client, deck_list_id):
    body = {"deck_list_id": deck_list_id, "turn_order": "first", "detected": True, "opponent_name": "   "}

    assert client.post("/api/matches", json=body).json()["opponent_name"] is None
