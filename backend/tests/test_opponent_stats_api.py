"""Seam 1: statistics of the opponent (ticket 14 of phase 1): the opponent's cards by
class, counted once per match, against my winrate against that class; and every
statistic filtered by opponent tag, with my winrate against each tag."""

import pytest

DRAGONCRAFT = 4
FORESTCRAFT = 1
OTOHIME_FAN = 10143210  # Dragoncraft
PYROMORPH = 10041110  # Dragoncraft
MAY = 10012110  # Forestcraft
PHILDAU = 10103110  # in my Swordcraft list


@pytest.fixture
def client(make_client):
    client = make_client()
    client.post("/api/catalog/sync")
    return client


def rival(client, deck_list_id, result, opponent_class_id=DRAGONCRAFT, plays=(), tags=(), record_status="complete", mine=()):
    """plays: (opponent turn number, card_id) the opponent played; mine: (my turn, card_id)."""
    match = client.post("/api/matches", json={"deck_list_id": deck_list_id, "turn_order": "first"}).json()
    events = [("opponent", turn, card_id) for turn, card_id in plays] + [("me", turn, card_id) for turn, card_id in mine]
    for player, number, card_id in sorted(events, key=lambda event: (event[1], event[0] == "opponent")):
        body = {"card_id": card_id, "kind": "card_play", "turn": {"player": player, "number": number}}
        response = client.post(f"/api/matches/{match['id']}/events", json=body)
        while response.status_code == 422 and response.json()["code"] == "turn_not_reached":
            client.post(f"/api/matches/{match['id']}/turns/next")
            response = client.post(f"/api/matches/{match['id']}/events", json=body)
        assert response.status_code == 201, response.json()
    for tag in tags:
        assert client.post(f"/api/matches/{match['id']}/opponent-tags", json={"tag": tag}).status_code == 200
    closed = client.post(
        f"/api/matches/{match['id']}/close",
        json={"result": result, "opponent_class_id": opponent_class_id, "record_status": record_status},
    )
    assert closed.status_code == 200, closed.json()


def opponent_cards(client, **params):
    response = client.get("/api/stats/opponent-cards", params=params)
    assert response.status_code == 200, response.json()
    return {entry["opponent_class_id"]: entry for entry in response.json()["classes"]}


def counts(group):
    return (group["n"], group["wins"])


def cards_of(entry):
    return {card["base_card_id"]: card for card in entry["cards"]}


def test_the_opponents_cards_are_counted_once_per_match_against_each_class(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(2, OTOHIME_FAN), (2, OTOHIME_FAN), (3, OTOHIME_FAN)])
    rival(client, deck_list_id, "loss", plays=[(2, OTOHIME_FAN), (4, PYROMORPH)])
    rival(client, deck_list_id, "win")
    rival(client, deck_list_id, "loss", FORESTCRAFT, plays=[(1, MAY)])

    classes = opponent_cards(client)

    assert list(classes) == [DRAGONCRAFT, FORESTCRAFT]  # the class I faced most first
    dragon = classes[DRAGONCRAFT]
    assert counts(dragon["matches"]) == (3, 2)
    assert [card["base_card_id"] for card in dragon["cards"]] == [OTOHIME_FAN, PYROMORPH]  # most seen first
    otohime = cards_of(dragon)[OTOHIME_FAN]
    assert otohime["name"] == "Abanico de Otohime"
    assert otohime["seen_rate"] == pytest.approx(2 / 3)
    assert counts(otohime["seen"]) == (2, 1)
    assert {turn["turn_number"]: counts(turn) for turn in otohime["by_turn"]} == {2: (2, 1), 3: (1, 1)}
    assert list(cards_of(classes[FORESTCRAFT])) == [MAY]


def test_incomplete_matches_count_and_invalid_ones_do_not(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(2, OTOHIME_FAN)], record_status="incomplete")
    rival(client, deck_list_id, "loss", plays=[(2, OTOHIME_FAN)], record_status="invalid")

    dragon = opponent_cards(client)[DRAGONCRAFT]

    assert counts(dragon["matches"]) == (1, 1)
    assert counts(cards_of(dragon)[OTOHIME_FAN]["seen"]) == (1, 1)


def test_an_opponents_card_is_compared_with_my_winrate_against_that_class(client, deck_list_id):
    for result in ["win"] * 5 + ["loss"] * 15:
        rival(client, deck_list_id, result, plays=[(3, PYROMORPH)])
    for _ in range(10):
        rival(client, deck_list_id, "win")

    pyromorph = cards_of(opponent_cards(client)[DRAGONCRAFT])[PYROMORPH]

    # 5 of 20 when it was played, against 15 of 30 against Dragoncraft
    versus = pyromorph["versus"]
    assert (versus["vs_deck"], versus["notable"]) == ("below", True)
    assert versus["adjusted"] == pytest.approx((5 + 10 * 0.5) / (20 + 10))
    assert pyromorph["by_turn"][0]["versus"]["vs_deck"] == "below"


def test_every_statistic_can_be_filtered_by_opponent_tag(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(2, OTOHIME_FAN)], tags=["Dragon rampa"], mine=[(2, PHILDAU)])
    rival(client, deck_list_id, "loss", plays=[(4, PYROMORPH)], tags=["Dragon aggro"], mine=[(3, PHILDAU)])

    tag = {"opponent_tag": "  DRAGON  rampa "}

    assert counts(client.get("/api/stats/winrate", params=tag).json()["overall"]) == (1, 1)
    phildau = next(card for card in client.get("/api/stats/cards", params=tag).json()["cards"] if card["base_card_id"] == PHILDAU)
    assert counts(phildau["played"]) == (1, 1)
    assert list(cards_of(opponent_cards(client, **tag)[DRAGONCRAFT])) == [OTOHIME_FAN]
    assert client.get("/api/stats/mulligan", params=tag).status_code == 200


def test_my_winrate_against_each_opponent_tag_most_played_first(client, deck_list_id):
    rival(client, deck_list_id, "win", tags=["Dragon rampa"])
    rival(client, deck_list_id, "loss", tags=["dragon rampa", "Control"])
    rival(client, deck_list_id, "win", tags=["Control"])
    rival(client, deck_list_id, "loss", tags=["Dragon rampa"])
    rival(client, deck_list_id, "win")  # no tag: not a matchup

    by_tag = client.get("/api/stats/winrate").json()["by_opponent_tag"]

    assert [(entry["tag"], counts(entry)) for entry in by_tag] == [("Dragon rampa", (3, 1)), ("Control", (2, 1))]


def test_the_opponents_cards_by_phase_with_the_matches_where_they_reached_each_phase(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(2, OTOHIME_FAN), (3, OTOHIME_FAN), (7, PYROMORPH)])
    rival(client, deck_list_id, "loss", plays=[(5, OTOHIME_FAN)])
    rival(client, deck_list_id, "win", plays=[(1, PYROMORPH)])

    dragon = opponent_cards(client)[DRAGONCRAFT]

    assert {entry["phase"]: entry["n"] for entry in dragon["reached"]} == {"early": 3, "mid": 2, "late": 1}
    otohime = cards_of(dragon)[OTOHIME_FAN]
    assert {entry["phase"]: counts(entry) for entry in otohime["by_phase"]} == {"early": (1, 1), "mid": (1, 0)}
    pyromorph = cards_of(dragon)[PYROMORPH]
    assert {entry["phase"]: counts(entry) for entry in pyromorph["by_phase"]} == {"early": (1, 1), "late": (1, 1)}
