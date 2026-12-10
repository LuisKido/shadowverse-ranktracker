"""Seam 1: per-card statistics built from matches recorded through the HTTP API.

The unit of "card x turn" is the combination match-card-turn: two copies played in the
same turn count once. "Played vs not played" compares the matches where the card was
played at least once with those where it was in the list and was not played."""

from dataclasses import replace

import pytest

from tests.fakes.latam import FakeLatamSource

PHILDAU = 10103110  # in the Swordcraft list
PHILDAU_REPRINT = 10103111  # same base card, another print (not in the list)
AMALIA = 10123140  # in the list
OTOHIME_FAN = 10143210  # Dragoncraft
TOKEN = 90021110  # Caballero: a generated card, never in a list
DRAGONCRAFT = 4


class ReprintLatamSource(FakeLatamSource):
    def fetch_cards(self):
        cards = super().fetch_cards()
        phildau = next(card for card in cards if card.card_id == PHILDAU)
        return cards + [replace(phildau, card_id=PHILDAU_REPRINT)]


@pytest.fixture
def client(make_client):
    client = make_client(ReprintLatamSource())
    client.post("/api/catalog/sync")
    return client


def play(client, deck_list_id, result, plays=(), turn_order="first", record_status="complete", detected=False):
    """plays: (my turn number, card_id, kind) or (player, turn number, card_id)."""
    match = client.post(
        "/api/matches", json={"deck_list_id": deck_list_id, "turn_order": turn_order, "detected": detected}
    ).json()
    for entry in plays:
        player, number, card_id, kind = entry if len(entry) == 4 else ("me", *entry, "card_play")
        response = client.post(
            f"/api/matches/{match['id']}/events",
            json={"card_id": card_id, "kind": kind, "turn": {"player": player, "number": number}},
        )
        if response.status_code == 422 and response.json()["code"] == "turn_not_reached":
            while True:  # advance until that turn exists, then record it
                current = client.post(f"/api/matches/{match['id']}/turns/next").json()["current_turn"]
                if current == {"player": player, "number": number}:
                    break
            response = client.post(f"/api/matches/{match['id']}/events", json={"card_id": card_id, "kind": kind})
        assert response.status_code == 201, response.json()
    closed = client.post(
        f"/api/matches/{match['id']}/close",
        json={"result": result, "opponent_class_id": DRAGONCRAFT, "record_status": record_status},
    )
    assert closed.status_code == 200, closed.json()


def card_stats(client, **params):
    response = client.get("/api/stats/cards", params=params)
    assert response.status_code == 200, response.json()
    return {card["base_card_id"]: card for card in response.json()["cards"]}


def counts(group):
    return (group["n"], group["wins"])


def by_turn(card):
    return {entry["turn_number"]: counts(entry) for entry in card["by_turn"]}


def test_winrate_by_the_turn_a_card_was_played_counting_a_match_card_turn_once(client, deck_list_id):
    play(client, deck_list_id, "win", [(2, PHILDAU), (2, PHILDAU)])
    play(client, deck_list_id, "loss", [(2, PHILDAU), (4, PHILDAU)])
    play(client, deck_list_id, "win", [(8, AMALIA)])

    phildau = card_stats(client)[PHILDAU]

    assert phildau["name"] == "Phildau, Guardia Leonino"
    assert by_turn(phildau) == {2: (2, 1), 4: (1, 0)}
    assert phildau["by_turn"][0]["winrate"] == pytest.approx(0.5)
    assert phildau["by_turn"][0]["small_sample"] is True


def test_played_is_compared_with_the_matches_where_it_was_in_the_list_and_was_not_played(client, deck_list_id):
    play(client, deck_list_id, "win", [(2, PHILDAU), (2, PHILDAU)])
    play(client, deck_list_id, "loss", [(8, AMALIA)])
    play(client, deck_list_id, "loss", [])

    stats = card_stats(client)

    assert (counts(stats[PHILDAU]["played"]), counts(stats[PHILDAU]["not_played"])) == ((1, 1), (2, 0))
    assert (counts(stats[AMALIA]["played"]), counts(stats[AMALIA]["not_played"])) == ((1, 0), (2, 1))


def test_only_complete_matches_count(client, deck_list_id):
    play(client, deck_list_id, "win", [(2, PHILDAU)])
    play(client, deck_list_id, "loss", [(2, PHILDAU)], record_status="incomplete")
    play(client, deck_list_id, "loss", [(2, PHILDAU)], record_status="invalid")

    assert counts(card_stats(client)[PHILDAU]["played"]) == (1, 1)


def test_a_reprint_counts_as_its_base_card(client, deck_list_id):
    play(client, deck_list_id, "win", [(2, PHILDAU)])
    play(client, deck_list_id, "loss", [(2, PHILDAU_REPRINT)])

    stats = card_stats(client)

    assert by_turn(stats[PHILDAU]) == {2: (2, 1)}
    assert PHILDAU_REPRINT not in stats


def test_only_my_card_plays_count(client, deck_list_id):
    play(client, deck_list_id, "win", [("opponent", 1, OTOHIME_FAN, "card_play"), ("me", 3, PHILDAU, "evolve")])

    stats = card_stats(client)

    assert OTOHIME_FAN not in stats
    assert counts(stats[PHILDAU]["played"]) == (0, 0)
    assert counts(stats[PHILDAU]["not_played"]) == (1, 1)


def test_filters_by_origin_and_by_the_general_filters(client, deck_list_id):
    play(client, deck_list_id, "win", [(2, PHILDAU)], detected=True)
    play(client, deck_list_id, "loss", [(2, PHILDAU)], turn_order="second")

    assert counts(card_stats(client)[PHILDAU]["played"]) == (2, 1)
    assert counts(card_stats(client, origin="detected")[PHILDAU]["played"]) == (1, 1)
    assert counts(card_stats(client, origin="manual")[PHILDAU]["played"]) == (1, 0)
    assert counts(card_stats(client, turn_order="second")[PHILDAU]["played"]) == (1, 0)
    assert card_stats(client, mode="casual") == {}


def test_cards_most_played_come_first(client, deck_list_id):
    play(client, deck_list_id, "win", [(2, PHILDAU), (8, AMALIA)])
    play(client, deck_list_id, "win", [(8, AMALIA)])

    ids = list(card_stats(client))

    assert ids[0] == AMALIA and ids[1] == PHILDAU


# --- The coach (2026-12-09): against the deck, adjusted for small samples, this turn or another.


def test_each_card_is_compared_with_the_deck_that_uses_it(client, deck_list_id):
    for result in ["win"] * 15 + ["loss"] * 5:
        play(client, deck_list_id, result, [(2, PHILDAU)])
    for result in ["win"] * 2 + ["loss"] * 8:
        play(client, deck_list_id, result, [(8, AMALIA)])

    stats = card_stats(client)

    phildau = stats[PHILDAU]  # 75 % played, against 57 % for the deck, over 20 matches
    assert counts(phildau["deck"]) == (30, 17)
    assert (phildau["played_vs_deck"]["vs_deck"], phildau["played_vs_deck"]["notable"]) == ("above", True)
    amalia = stats[AMALIA]  # 20 %, but only 10 matches
    assert (amalia["played_vs_deck"]["vs_deck"], amalia["played_vs_deck"]["notable"]) == ("below", False)
    turn_2 = phildau["by_turn"][0]
    assert (turn_2["versus"]["vs_deck"], turn_2["versus"]["notable"]) == ("above", True)


def test_a_small_sample_is_adjusted_towards_the_decks_winrate(client, deck_list_id):
    for _ in range(3):
        play(client, deck_list_id, "win", [(8, AMALIA)])
    for result in ["win"] * 2 + ["loss"] * 5:
        play(client, deck_list_id, result, [])

    amalia = card_stats(client)[AMALIA]

    # 3 of 3 played; the deck wins 5 of 10: (3 + 10 x 0.5) / (3 + 10)
    assert counts(amalia["deck"]) == (10, 5)
    assert amalia["played_vs_deck"]["adjusted"] == pytest.approx(8 / 13)
    assert amalia["by_turn"][0]["versus"]["adjusted"] == pytest.approx(8 / 13)


def test_each_turn_is_compared_with_playing_the_card_on_another_turn(client, deck_list_id):
    play(client, deck_list_id, "win", [(2, PHILDAU)])
    play(client, deck_list_id, "win", [(2, PHILDAU), (5, PHILDAU)])
    play(client, deck_list_id, "loss", [(5, PHILDAU)])
    play(client, deck_list_id, "loss", [(6, PHILDAU)])

    phildau = card_stats(client)[PHILDAU]

    other_turns = {entry["turn_number"]: counts(entry["other_turns"]) for entry in phildau["by_turn"]}
    assert other_turns == {2: (2, 0), 5: (2, 1), 6: (3, 2)}


def test_a_generated_card_is_compared_with_the_decks_it_was_played_with(client, deck_list_id):
    play(client, deck_list_id, "win", [(4, TOKEN)])
    play(client, deck_list_id, "loss", [])

    token = card_stats(client)[TOKEN]

    assert counts(token["deck"]) == (2, 1)
    assert token["played_vs_deck"]["vs_deck"] == "above"


def by_phase(card):
    return {entry["phase"]: counts(entry) for entry in card["by_phase"]}


def test_winrate_by_the_phase_a_card_was_played_counting_a_match_once_per_phase(client, deck_list_id):
    play(client, deck_list_id, "win", [(2, PHILDAU), (3, PHILDAU)])  # early twice: counts once
    play(client, deck_list_id, "loss", [(2, PHILDAU), (5, PHILDAU)])
    play(client, deck_list_id, "win", [(9, PHILDAU)])

    phildau = card_stats(client)[PHILDAU]

    assert by_phase(phildau) == {"early": (2, 1), "mid": (1, 0), "late": (1, 1)}
    assert [entry["phase"] for entry in phildau["by_phase"]] == ["early", "mid", "late"]
    assert phildau["by_phase"][0]["versus"]["adjusted"] is not None
