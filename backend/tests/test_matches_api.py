from datetime import UTC, datetime, timedelta

from tests.fakes.latam import SWORDCRAFT_LINK
from tests.matches import start_match


def test_a_new_match_is_ranked_rotation_and_in_progress(client, deck_list_id):
    match = start_match(client, deck_list_id)

    assert match["deck_list"]["id"] == deck_list_id
    assert match["deck_list"]["deck_name"] == "Swordcraft Imperial"
    assert match["turn_order"] == "first"
    assert match["mode"] == "ranked"
    assert match["format"] == "rotation"
    assert match["closed_at"] is None
    assert match["events"] == []
    assert client.get("/api/matches/current").json() == match


def test_there_is_no_current_match_before_starting_one(client):
    response = client.get("/api/matches/current")

    assert response.status_code == 200
    assert response.json() is None


def turns_seen(client, match, advances):
    seen = [match["current_turn"]]
    for _ in range(advances):
        response = client.post(f"/api/matches/{match['id']}/turns/next")
        assert response.status_code == 200
        seen.append(response.json()["current_turn"])
    return [(turn["player"], turn["number"]) for turn in seen]


def test_going_first_i_open_and_turns_alternate_numbered_per_player(client, deck_list_id):
    match = start_match(client, deck_list_id, turn_order="first")

    assert turns_seen(client, match, 3) == [("me", 1), ("opponent", 1), ("me", 2), ("opponent", 2)]


def test_going_second_the_opponent_opens(client, deck_list_id):
    match = start_match(client, deck_list_id, turn_order="second")

    assert turns_seen(client, match, 3) == [("opponent", 1), ("me", 1), ("opponent", 2), ("me", 2)]


def test_the_current_turn_survives_reloading_the_match(client, deck_list_id):
    match = start_match(client, deck_list_id)
    client.post(f"/api/matches/{match['id']}/turns/next")

    assert client.get("/api/matches/current").json()["current_turn"] == {"player": "opponent", "number": 1}


def test_only_one_match_can_be_in_progress(client, deck_list_id):
    start_match(client, deck_list_id)

    response = client.post("/api/matches", json={"deck_list_id": deck_list_id, "turn_order": "second"})

    assert response.status_code == 409
    assert response.json()["code"] == "match_in_progress"


PHILDAU = 10103110  # in the Swordcraft list
AMALIA = 10123140  # in the Swordcraft list


def play(client, match, card_id):
    return client.post(f"/api/matches/{match['id']}/events", json={"card_id": card_id})


def test_a_card_play_is_recorded_in_my_current_turn_with_its_exact_time(client, deck_list_id):
    match = start_match(client, deck_list_id, turn_order="second")  # 2 PP on my turn 1: Phildau costs 2
    client.post(f"/api/matches/{match['id']}/turns/next")
    before = datetime.now(UTC)

    response = play(client, match, PHILDAU)

    after = datetime.now(UTC)
    assert response.status_code == 201
    assert response.json()["warnings"] == []
    [event] = response.json()["match"]["events"]
    assert event["player"] == "me"
    assert event["turn_number"] == 1
    assert event["kind"] == "card_play"
    assert event["card_id"] == PHILDAU
    assert event["card_name"] == "Phildau, Guardia Leonino"
    assert before <= datetime.fromisoformat(event["recorded_at"]) <= after


def test_the_same_card_can_be_played_several_times_and_turns_are_kept_apart(client, deck_list_id):
    match = start_match(client, deck_list_id)
    play(client, match, PHILDAU)
    play(client, match, PHILDAU)
    client.post(f"/api/matches/{match['id']}/turns/next")
    client.post(f"/api/matches/{match['id']}/turns/next")
    play(client, match, AMALIA)

    events = client.get("/api/matches/current").json()["events"]

    assert [(event["card_id"], event["turn_number"]) for event in events] == [(PHILDAU, 1), (PHILDAU, 1), (AMALIA, 2)]


SWORDCRAFT_KNIGHT = 90021110  # Caballero: a Swordcraft generated card
MAY = 10012110  # May, Elfa Viajera: Forestcraft, not in the Swordcraft list


def test_a_card_missing_from_the_catalog_is_rejected(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = play(client, match, 99999999)

    assert response.status_code == 422
    assert response.json()["code"] == "unknown_card"
    assert client.get("/api/matches/current").json()["events"] == []


def test_playing_a_card_outside_my_list_is_recorded_with_a_warning(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = play(client, match, MAY)

    assert response.status_code == 201
    assert [warning["code"] for warning in response.json()["warnings"]] == ["card_not_in_deck_list"]
    assert len(response.json()["match"]["events"]) == 1


def test_playing_a_generated_card_needs_no_warning(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = play(client, match, SWORDCRAFT_KNIGHT)

    assert response.status_code == 201
    assert response.json()["warnings"] == []


def test_undo_removes_the_last_recorded_event(client, deck_list_id):
    match = start_match(client, deck_list_id)
    play(client, match, PHILDAU)
    play(client, match, AMALIA)

    response = client.delete(f"/api/matches/{match['id']}/events/last")

    assert response.status_code == 200
    assert [event["card_id"] for event in response.json()["events"]] == [PHILDAU]


def test_undo_with_nothing_recorded_changes_nothing(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = client.delete(f"/api/matches/{match['id']}/events/last")

    assert response.status_code == 200
    assert response.json()["events"] == []


DRAGONCRAFT = 4


def close(client, match, **fields):
    body = {"result": "win", "concession": False, "record_status": "complete"} | fields
    return client.post(f"/api/matches/{match['id']}/close", json=body)


def test_the_opponent_class_and_a_note_can_be_set_at_any_time(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = client.patch(f"/api/matches/{match['id']}", json={"opponent_class_id": DRAGONCRAFT, "note": "Rampa"})

    assert response.status_code == 200
    assert response.json()["opponent_class_id"] == DRAGONCRAFT
    assert response.json()["note"] == "Rampa"


def test_closing_records_the_result_and_ends_the_match(client, deck_list_id):
    match = start_match(client, deck_list_id)
    client.patch(f"/api/matches/{match['id']}", json={"opponent_class_id": DRAGONCRAFT})

    response = close(client, match, result="loss", concession=True, record_status="incomplete", note="Me rendí")

    assert response.status_code == 200
    closed = response.json()
    assert (closed["result"], closed["concession"], closed["record_status"], closed["note"]) == (
        "loss",
        True,
        "incomplete",
        "Me rendí",
    )
    assert datetime.fromisoformat(closed["closed_at"]).utcoffset() == timedelta(0)
    assert client.get("/api/matches/current").json() is None


def test_the_opponent_class_can_be_given_when_closing(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = close(client, match, opponent_class_id=DRAGONCRAFT)

    assert response.status_code == 200
    assert response.json()["opponent_class_id"] == DRAGONCRAFT


def test_closing_requires_the_opponent_class(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = close(client, match)

    assert response.status_code == 422
    assert response.json()["code"] == "opponent_class_required"
    assert client.get("/api/matches/current").json()["closed_at"] is None


def test_closing_requires_a_result(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = close(client, match, result=None, opponent_class_id=DRAGONCRAFT)

    assert response.status_code == 422
    assert client.get("/api/matches/current").json()["closed_at"] is None


def test_a_closed_match_takes_no_more_events_from_the_recording_flow(client, deck_list_id):
    match = start_match(client, deck_list_id)
    play(client, match, PHILDAU)
    close(client, match, opponent_class_id=DRAGONCRAFT)

    responses = [
        play(client, match, AMALIA),
        client.post(f"/api/matches/{match['id']}/turns/next"),
        client.delete(f"/api/matches/{match['id']}/events/last"),
    ]

    assert [(response.status_code, response.json()["code"]) for response in responses] == [(409, "match_closed")] * 3


def test_a_new_match_can_start_once_the_previous_one_is_closed(client, deck_list_id):
    match = start_match(client, deck_list_id)
    close(client, match, opponent_class_id=DRAGONCRAFT)

    assert start_match(client, deck_list_id, turn_order="second")["id"] != match["id"]


def test_new_matches_default_to_ranked_rotation_with_no_list_until_there_is_one(client):
    assert client.get("/api/matches/defaults").json() == {"deck_list_id": None, "mode": "ranked", "format": "rotation"}


def test_a_deck_just_imported_is_the_one_new_matches_use(client, deck_list_id):
    """It was imported to be played: the detector picks it up for the next match."""
    match = start_match(client, deck_list_id)
    close(client, match, opponent_class_id=DRAGONCRAFT)

    newer = client.post("/api/decks", json={"name": "Otro Sword", "link": SWORDCRAFT_LINK}).json()["current_list"]["id"]

    assert client.get("/api/matches/defaults").json()["deck_list_id"] == newer


def test_the_list_chosen_for_new_matches_is_remembered(client, deck_list_id):
    newer = client.post("/api/decks", json={"name": "Otro Sword", "link": SWORDCRAFT_LINK}).json()["current_list"]["id"]

    response = client.put("/api/matches/defaults", json={"deck_list_id": deck_list_id})

    assert response.status_code == 200
    assert client.get("/api/matches/defaults").json()["deck_list_id"] == deck_list_id
    assert newer != deck_list_id
    assert client.put("/api/matches/defaults", json={"deck_list_id": 999}).status_code == 404


def test_a_chosen_list_that_was_deleted_falls_back_to_the_last_used_one(client, deck_list_id):
    match = start_match(client, deck_list_id)
    close(client, match, opponent_class_id=DRAGONCRAFT)
    other = client.post("/api/decks", json={"name": "Otro Sword", "link": SWORDCRAFT_LINK}).json()
    client.delete(f"/api/decks/{other['id']}")

    assert client.get("/api/matches/defaults").json()["deck_list_id"] == deck_list_id


def test_the_deck_list_of_a_match_can_be_corrected_even_once_closed(client, deck_list_id):
    match = start_match(client, deck_list_id)
    close(client, match, opponent_class_id=DRAGONCRAFT)
    other = client.post("/api/decks", json={"name": "Otro Sword", "link": SWORDCRAFT_LINK}).json()["current_list"]["id"]

    response = client.patch(f"/api/matches/{match['id']}", json={"deck_list_id": other})

    assert response.status_code == 200
    assert response.json()["deck_list"]["id"] == other
    assert client.patch(f"/api/matches/{match['id']}", json={"deck_list_id": 999}).status_code == 404


def test_new_matches_default_to_the_last_used_list(client, deck_list_id):
    match = start_match(client, deck_list_id)
    close(client, match, opponent_class_id=DRAGONCRAFT)

    assert client.get("/api/matches/defaults").json()["deck_list_id"] == deck_list_id


def test_the_match_lists_every_turn_played_so_far_in_order(client, deck_list_id):
    match = start_match(client, deck_list_id, turn_order="second")
    client.post(f"/api/matches/{match['id']}/turns/next")
    client.post(f"/api/matches/{match['id']}/turns/next")

    turns = client.get("/api/matches/current").json()["turns"]

    assert turns == [
        {"player": "opponent", "number": 1},
        {"player": "me", "number": 1},
        {"player": "opponent", "number": 2},
    ]
