"""Seam 1: winrate statistics built from matches recorded through the HTTP API."""

import pytest

from tests.matches import start_match

DRAGONCRAFT = 4
FORESTCRAFT = 1


def play(client, deck_list_id, result, opponent_class_id=DRAGONCRAFT, turn_order="first", record_status="complete", mode="ranked", detected=False):
    match = client.post(
        "/api/matches",
        json={"deck_list_id": deck_list_id, "turn_order": turn_order, "mode": mode, "detected": detected},
    ).json()
    response = client.post(
        f"/api/matches/{match['id']}/close",
        json={"result": result, "opponent_class_id": opponent_class_id, "record_status": record_status},
    )
    assert response.status_code == 200, response.json()
    return response.json()


def winrate(client, **params):
    response = client.get("/api/stats/winrate", params=params)
    assert response.status_code == 200, response.json()
    return response.json()


def counts(group):
    return (group["n"], group["wins"])


def test_with_no_matches_every_group_is_empty(client):
    stats = winrate(client)

    assert counts(stats["overall"]) == (0, 0)
    assert stats["overall"]["winrate"] is None
    assert stats["by_opponent_class"] == [] and stats["by_turn_order"] == []


def test_invalid_unfinished_and_resultless_matches_do_not_count_but_incomplete_ones_do(client, deck_list_id):
    play(client, deck_list_id, "win")
    play(client, deck_list_id, "loss", record_status="incomplete")
    play(client, deck_list_id, "win", record_status="invalid")
    play(client, deck_list_id, None, opponent_class_id=None, record_status="incomplete", detected=True)
    start_match(client, deck_list_id)  # in progress

    assert counts(winrate(client)["overall"]) == (2, 1)


def test_matches_are_grouped_by_opponent_class_and_by_turn_order(client, deck_list_id):
    play(client, deck_list_id, "win", DRAGONCRAFT, "first")
    play(client, deck_list_id, "win", DRAGONCRAFT, "second")
    play(client, deck_list_id, "loss", FORESTCRAFT, "second")
    play(client, deck_list_id, "win", None, "first", record_status="incomplete", detected=True)

    stats = winrate(client)

    assert {g["opponent_class_id"]: counts(g) for g in stats["by_opponent_class"]} == {
        DRAGONCRAFT: (2, 2), FORESTCRAFT: (1, 0), None: (1, 1)
    }
    assert {g["turn_order"]: counts(g) for g in stats["by_turn_order"]} == {"first": (2, 2), "second": (2, 1)}
    assert [g["opponent_class_id"] for g in stats["by_opponent_class"]][0] == DRAGONCRAFT  # most played first


def test_each_group_has_its_winrate_and_the_95_percent_wilson_interval(client, deck_list_id):
    for result in ["win"] * 7 + ["loss"] * 3:
        play(client, deck_list_id, result)

    overall = winrate(client)["overall"]

    assert overall["winrate"] == pytest.approx(0.7)
    assert overall["ci_low"] == pytest.approx(0.3968, abs=1e-4)
    assert overall["ci_high"] == pytest.approx(0.8922, abs=1e-4)
    assert overall["small_sample"] is False


def test_groups_below_the_threshold_are_marked_as_small_samples(client, deck_list_id):
    for _ in range(3):
        play(client, deck_list_id, "win")

    assert winrate(client)["overall"]["small_sample"] is True
    assert winrate(client, small_sample=3)["overall"]["small_sample"] is False


def test_filters_by_turn_order_opponent_class_deck_and_mode(client, deck_list_id):
    play(client, deck_list_id, "win", DRAGONCRAFT, "first")
    play(client, deck_list_id, "loss", FORESTCRAFT, "second")
    play(client, deck_list_id, "loss", DRAGONCRAFT, "first", mode="casual")
    deck_id = next(d["id"] for d in client.get("/api/decks").json() if d["current_list"]["id"] == deck_list_id)

    assert counts(winrate(client)["overall"]) == (2, 1)  # ranked by default
    assert counts(winrate(client, mode="casual")["overall"]) == (1, 0)
    assert counts(winrate(client, turn_order="second")["overall"]) == (1, 0)
    assert counts(winrate(client, opponent_class_id=DRAGONCRAFT)["overall"]) == (1, 1)
    assert counts(winrate(client, deck_id=deck_id)["overall"]) == (2, 1)
    assert counts(winrate(client, deck_id=deck_id + 1)["overall"]) == (0, 0)
    assert counts(winrate(client, deck_list_id=deck_list_id)["overall"]) == (2, 1)


def test_filters_by_origin(client, deck_list_id):
    play(client, deck_list_id, "win", detected=True)
    play(client, deck_list_id, "loss")

    assert counts(winrate(client, origin="detected")["overall"]) == (1, 1)
    assert counts(winrate(client, origin="manual")["overall"]) == (1, 0)
