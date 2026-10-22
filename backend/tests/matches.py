"""Helpers for tests that drive matches through the API."""


def start_match(client, deck_list_id, turn_order="first"):
    response = client.post("/api/matches", json={"deck_list_id": deck_list_id, "turn_order": turn_order})
    assert response.status_code == 201, response.json()
    return response.json()
