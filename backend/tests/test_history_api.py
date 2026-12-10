"""Seam: the match history through the HTTP API: list, detail and delete."""

from tests.matches import start_match

PHILDAU = 10103110  # in the Swordcraft list
AMALIA = 10123140
COCHERA = 10022110
DRAGONCRAFT = 4


def close(client, match, result="win", opponent_class_id=DRAGONCRAFT, record_status="complete"):
    response = client.post(
        f"/api/matches/{match['id']}/close",
        json={"result": result, "opponent_class_id": opponent_class_id, "record_status": record_status},
    )
    assert response.status_code == 200, response.json()
    return response.json()


def test_the_history_lists_every_match_newest_first_with_its_summary(client, deck_list_id):
    first = start_match(client, deck_list_id, turn_order="second")
    client.post(f"/api/matches/{first['id']}/events", json={"card_id": PHILDAU})
    client.post(f"/api/matches/{first['id']}/turns/next")
    close(client, first, result="loss")
    second = client.post("/api/matches", json={"deck_list_id": deck_list_id, "turn_order": "first", "detected": True}).json()

    history = client.get("/api/matches").json()

    assert [entry["id"] for entry in history] == [second["id"], first["id"]]
    older = history[1]
    assert older["deck_name"] == "Swordcraft Imperial"
    assert older["deck_list_id"] == deck_list_id
    assert (older["turn_order"], older["opponent_class_id"], older["result"], older["record_status"]) == (
        "second", DRAGONCRAFT, "loss", "complete"
    )
    assert (older["turns"], older["events"], older["detected"]) == (2, 1, False)
    assert older["closed_at"] is not None and older["started_at"] is not None
    newer = history[0]
    assert (newer["closed_at"], newer["result"], newer["detected"]) == (None, None, True)



def test_the_history_shows_who_i_played_and_our_points(client, deck_list_id):
    """Ticket 32: as the VS screen showed them; unknown when live did not see it."""
    body = {"deck_list_id": deck_list_id, "turn_order": "first", "detected": True, "opponent_name": "MrDeath", "opponent_points": 49461, "my_points": 16773}
    close(client, client.post("/api/matches", json=body).json())
    start_match(client, deck_list_id)

    newer, older = client.get("/api/matches").json()

    assert (older["opponent_name"], older["opponent_points"], older["my_points"]) == ("MrDeath", 49461, 16773)
    assert (newer["opponent_name"], newer["opponent_points"], newer["my_points"]) == (None, None, None)

def test_a_match_can_be_opened_by_id(client, deck_list_id):
    match = start_match(client, deck_list_id)
    client.post(f"/api/matches/{match['id']}/events", json={"card_id": PHILDAU})
    close(client, match)

    detail = client.get(f"/api/matches/{match['id']}")

    assert detail.status_code == 200
    assert [event["card_id"] for event in detail.json()["events"]] == [PHILDAU]
    assert client.get("/api/matches/999").status_code == 404


def test_deleting_a_match_removes_it_with_its_events_mulligan_and_tags(client, deck_list_id):
    match = start_match(client, deck_list_id)
    client.post(f"/api/matches/{match['id']}/events", json={"card_id": PHILDAU})
    client.put(
        f"/api/matches/{match['id']}/mulligan",
        json={"opening_hand": [{"card_id": c, "kept": True} for c in (PHILDAU, AMALIA, COCHERA, AMALIA)], "replacements": []},
    )
    client.post(f"/api/matches/{match['id']}/opponent-tags", json={"tag": "aggro"})
    close(client, match)

    response = client.delete(f"/api/matches/{match['id']}")

    assert response.status_code == 204
    assert client.get(f"/api/matches/{match['id']}").status_code == 404
    assert client.get("/api/matches").json() == []
    assert client.delete(f"/api/matches/{match['id']}").status_code == 404


def test_the_match_in_progress_can_be_deleted_too(client, deck_list_id):
    match = start_match(client, deck_list_id)

    assert client.delete(f"/api/matches/{match['id']}").status_code == 204
    assert client.get("/api/matches/current").json() is None
