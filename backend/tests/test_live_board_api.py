"""Seam 1: the live board of the match in progress (ticket 12 of phase 2): the field
as live reads it, what the opponent tends to play on their next turn, and my cards
that go with winning on my turn."""

import pytest

from ranktracker.card_effects import CardEffects, Effect, Search
from tests.test_card_stats_api import TOKEN, play
from tests.test_mulligan_stats_api import ALBERT, COCHERA, LANCERA, ZIRCONIA
from tests.test_opponent_stats_api import DRAGONCRAFT, OTOHIME_FAN, PHILDAU, PYROMORPH, rival

AMALIA = 10123140  # in my Swordcraft list

FIELD = {
    "opponent_leader": 18,
    "my_leader": None,
    "opponent": [{"name": "Abanico de Otohime", "attack": 2, "defense": 2}],
    "me": [{"name": None, "attack": 1, "defense": None}],
}


@pytest.fixture
def client(make_client):
    client = make_client()
    client.post("/api/catalog/sync")
    return client


def board(client):
    response = client.get("/api/live/board")
    assert response.status_code == 200, response.json()
    return response.json()


def start(client, deck_list_id, turn_order="first"):
    response = client.post("/api/matches", json={"deck_list_id": deck_list_id, "turn_order": turn_order, "detected": True})
    assert response.status_code == 201, response.json()
    return response.json()


def next_turn(client, match):
    return client.post(f"/api/matches/{match['id']}/turns/next").json()


def facing_dragoncraft(client, match):
    """What live's recorder does once the opponent plays a card of their class."""
    assert client.patch(f"/api/matches/{match['id']}", json={"opponent_class_id": DRAGONCRAFT}).status_code == 200


def opponent_plays(client, match, card_id):
    response = client.post(f"/api/matches/{match['id']}/events", json={"card_id": card_id, "kind": "card_play"})
    assert response.status_code == 201, response.json()


def test_there_is_no_board_without_a_match_in_progress(client):
    assert board(client) is None


def test_the_field_live_reads_is_on_the_board_until_the_match_closes(client, deck_list_id):
    assert client.put("/api/live/field", json=FIELD).status_code == 200  # live may read it just before the match exists
    match = start(client, deck_list_id)

    field = board(client)["field"]
    assert {key: field[key] for key in FIELD} == FIELD
    assert 0 <= field["age_seconds"] < 5

    client.post(f"/api/matches/{match['id']}/close", json={"result": "win", "opponent_class_id": DRAGONCRAFT, "record_status": "complete"})
    assert board(client) is None
    start(client, deck_list_id)
    assert board(client)["field"] is None  # the last match's field does not carry over


def test_the_board_shows_what_the_opponent_tends_to_play_on_their_next_turn(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(2, OTOHIME_FAN), (3, PYROMORPH)])
    rival(client, deck_list_id, "loss", plays=[(2, OTOHIME_FAN), (3, PYROMORPH)])
    rival(client, deck_list_id, "loss", plays=[(2, OTOHIME_FAN), (2, PYROMORPH)])
    rival(client, deck_list_id, "win")
    match = start(client, deck_list_id)
    next_turn(client, match)  # their turn 1
    opponent_plays(client, match, OTOHIME_FAN)
    facing_dragoncraft(client, match)
    next_turn(client, match)  # my turn 2: their next turn is their 2nd

    opponent = board(client)["opponent"]

    assert (opponent["opponent_class_id"], opponent["turn_number"]) == (DRAGONCRAFT, 2)
    assert (opponent["matches"]["n"], opponent["tag"]) == (4, None)
    plays = [(entry["base_card_id"], entry["seen_on_turn"], entry["share"], entry["played_this_match"]) for entry in opponent["plays"]]
    assert plays == [(OTOHIME_FAN, 3, pytest.approx(0.75), True), (PYROMORPH, 1, pytest.approx(0.25), False)]


def test_during_their_turn_the_board_looks_at_that_turn(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(1, PYROMORPH)])
    match = start(client, deck_list_id)
    next_turn(client, match)  # their turn 1
    opponent_plays(client, match, PYROMORPH)
    facing_dragoncraft(client, match)

    opponent = board(client)["opponent"]

    assert opponent["turn_number"] == 1
    assert [entry["base_card_id"] for entry in opponent["plays"]] == [PYROMORPH]


def test_until_the_opponents_class_is_known_there_are_no_likely_plays(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(1, PYROMORPH)])
    start(client, deck_list_id, turn_order="second")

    opponent = board(client)["opponent"]

    assert (opponent["opponent_class_id"], opponent["turn_number"], opponent["plays"]) == (None, 1, [])


def test_the_opponent_tag_of_the_match_narrows_the_likely_plays(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(1, OTOHIME_FAN)], tags=["Dragon rampa"])
    rival(client, deck_list_id, "win", plays=[(1, PYROMORPH)], tags=["Dragon aggro"])
    match = start(client, deck_list_id, turn_order="second")
    facing_dragoncraft(client, match)
    client.post(f"/api/matches/{match['id']}/opponent-tags", json={"tag": "dragon rampa"})

    opponent = board(client)["opponent"]

    assert (opponent["tag"], opponent["matches"]["n"]) == ("dragon rampa", 1)
    assert [entry["base_card_id"] for entry in opponent["plays"]] == [OTOHIME_FAN]


def my_event(client, match, card_id, kind):
    response = client.post(f"/api/matches/{match['id']}/events", json={"card_id": card_id, "kind": kind})
    assert response.status_code == 201, response.json()


def mulligan(client, match, kept, returned, replacements):
    body = {
        "opening_hand": [{"card_id": card, "kept": True} for card in kept] + [{"card_id": card, "kept": False} for card in returned],
        "replacements": list(replacements),
    }
    assert client.put(f"/api/matches/{match['id']}/mulligan", json=body).status_code == 200


def history(client, deck_list_id):
    """Phildau on my turn 2 wins 15 of 20; Amalia on my turn 2 wins 2 of 10."""
    for result in ["win"] * 15 + ["loss"] * 5:
        play(client, deck_list_id, result, [(2, PHILDAU)])
    for result in ["win"] * 2 + ["loss"] * 8:
        play(client, deck_list_id, result, [(2, AMALIA)])


def test_my_known_hand_is_the_mulligan_plus_cards_added_minus_cards_played(client, deck_list_id):
    history(client, deck_list_id)
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)  # their turn 1
    next_turn(client, match)  # my turn 2
    my_event(client, match, COCHERA, "card_play")  # costs 2
    my_event(client, match, TOKEN, "card_added")

    mine = board(client)["mine"]

    assert mine["turn_number"] == 2
    assert mine["mulligan_known"] is True
    assert sorted(card["base_card_id"] for card in mine["hand"]) == sorted([PHILDAU, LANCERA, ALBERT, TOKEN])
    phildau = next(card for card in mine["hand"] if card["base_card_id"] == PHILDAU)
    assert (phildau["on_turn"]["n"], phildau["on_turn"]["wins"]) == (20, 15)
    assert phildau["suggestion"] == "play"
    albert = next(card for card in mine["hand"] if card["base_card_id"] == ALBERT)
    assert (albert["on_turn"], albert["suggestion"]) == (None, "few_data")  # never played on turn 2


def test_the_cards_i_may_have_drawn_are_the_rest_of_my_list_i_can_pay_this_turn(client, deck_list_id):
    history(client, deck_list_id)
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)
    next_turn(client, match)  # my turn 2

    mine = board(client)["mine"]
    hand = {card["base_card_id"] for card in mine["hand"]}

    assert mine["playable"], "the list has cards of cost 2 or less"
    assert all(card["cost"] <= 2 for card in mine["playable"])
    assert not hand & {card["base_card_id"] for card in mine["playable"]}
    assert AMALIA not in {card["base_card_id"] for card in mine["playable"]}  # costs 8


def test_without_a_mulligan_only_the_cards_added_are_known(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="second")
    next_turn(client, match)  # my turn 1
    my_event(client, match, TOKEN, "card_added")

    mine = board(client)["mine"]

    assert mine["mulligan_known"] is False
    assert [card["base_card_id"] for card in mine["hand"]] == [TOKEN]


def test_a_play_i_could_not_pay_leaves_the_card_in_my_known_hand(client, deck_list_id):
    """Sinciro shows enlarged when its Fusion is used, and stays in the hand."""
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, AMALIA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    my_event(client, match, AMALIA, "card_play")  # my turn 1: Amalia costs 8

    hand = {card["base_card_id"] for card in board(client)["mine"]["hand"]}

    assert AMALIA in hand


def test_going_second_the_cards_i_may_have_drawn_count_the_extra_play_point(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="second")
    next_turn(client, match)
    next_turn(client, match)
    next_turn(client, match)  # my turn 2

    mine = board(client)["mine"]

    assert (mine["play_points"], mine["extra_play_point"]) == (3, True)
    assert max(card["cost"] for card in mine["playable"]) == 3


def list_copies(match):
    """Copies of each base card in the match's list (no generated cards)."""
    copies = {}
    for card in match["deck_list"]["cards"]:
        if not card["is_token"]:
            copies[card["base_card_id"]] = copies.get(card["base_card_id"], 0) + card["copies"]
    return copies


def cheap_card_outside(match, excluded):
    return next(
        card["card_id"]
        for card in match["deck_list"]["cards"]
        if card["cost"] <= 2 and not card["is_token"] and card["base_card_id"] not in excluded
    )


def deck_card(deck, base_card_id):
    return next((card for card in deck["cards"] if card["base_card_id"] == base_card_id), None)


def test_my_deck_is_my_list_minus_the_hand_after_the_mulligan_and_my_draws(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)
    next_turn(client, match)  # my turn 2: going first, one draw so far
    copies = list_copies(match)
    total = sum(copies.values())

    deck = board(client)["mine"]["deck"]

    assert (deck["total"], deck["draws"], deck["in_deck"], deck["unknown_in_hand"]) == (total, 1, total - 5, 1)
    zirconia = deck_card(deck, ZIRCONIA)  # returned: back in the deck
    assert zirconia["copies_left"] == copies[ZIRCONIA]
    assert zirconia["draw_chance"] == pytest.approx(copies[ZIRCONIA] / (total - 4))
    assert deck_card(deck, PHILDAU)["copies_left"] == copies[PHILDAU] - 1


def test_a_card_of_my_list_i_played_and_did_not_hold_was_drawn(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="second")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)  # my turn 1: going second, I draw
    drawn = cheap_card_outside(match, {PHILDAU, COCHERA, LANCERA, ALBERT})
    my_event(client, match, drawn, "card_play")
    copies = list_copies(match)
    total = sum(copies.values())

    deck = board(client)["mine"]["deck"]

    assert (deck["draws"], deck["in_deck"], deck["unknown_in_hand"]) == (1, total - 5, 0)
    assert (deck_card(deck, drawn) or {"copies_left": 0})["copies_left"] == copies[drawn] - 1


def test_a_card_of_my_list_added_to_my_hand_leaves_the_deck_and_a_generated_one_does_not(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="second")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)  # my turn 1
    my_event(client, match, ZIRCONIA, "card_added")
    my_event(client, match, TOKEN, "card_added")
    copies = list_copies(match)
    total = sum(copies.values())

    deck = board(client)["mine"]["deck"]

    assert (deck["in_deck"], deck["unknown_in_hand"]) == (total - 6, 1)
    assert deck_card(deck, ZIRCONIA)["copies_left"] == copies[ZIRCONIA] - 1


def test_drawn_cards_played_beyond_my_draws_were_drawn_by_effects(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="second")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)  # my turn 1: one draw
    drawn = cheap_card_outside(match, {PHILDAU, COCHERA, LANCERA, ALBERT})
    for _ in range(2):  # two drawn cards played with one draw: an effect drew the other
        my_event(client, match, drawn, "card_play")
    copies = list_copies(match)
    total = sum(copies.values())

    deck = board(client)["mine"]["deck"]

    assert (deck["draws"], deck["effect_draws"], deck["unknown_in_hand"], deck["in_deck"]) == (1, 1, 0, total - 6)
    assert deck["over_copies"] == []


def test_plays_beyond_the_copies_in_my_list_are_not_counted_and_are_named(client, deck_list_id):
    """The game shows some cards enlarged when they are not played (a Fusion)."""
    match = start(client, deck_list_id, turn_order="second")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)
    copies = list_copies(match)
    for _ in range(copies[PHILDAU] + 1):
        my_event(client, match, PHILDAU, "card_play")

    deck = board(client)["mine"]["deck"]

    assert deck_card(deck, PHILDAU) is None  # every copy left the deck, no more
    assert deck["over_copies"] == ["Phildau, Guardia Leonino"]
    assert sum(card["copies_left"] for card in deck["cards"]) == sum(copies.values()) - 4 - (copies[PHILDAU] - 1)


# --- What card_effects.json says the cards of my list do (ticket 15 of phase 2) ----------

EFFECTS = {
    COCHERA: CardEffects(COCHERA, "Cochera Real", (Effect(draws=1, generates=(TOKEN,)), Effect(draws=2, conditional=True))),
    PHILDAU: CardEffects(
        PHILDAU, "Phildau, Guardia Leonino", (Effect(searches=(Search(name="Zirconia, Guardia Coronacero"), Search(type="follower"))),)
    ),
    LANCERA: CardEffects(LANCERA, "Lancera Luminosa", (Effect(banishes_duplicates=True),)),
}


@pytest.fixture
def effects_client(make_client):
    client = make_client(card_effects=EFFECTS)
    client.post("/api/catalog/sync")
    return client


def at_my_turn_1_going_second(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="second")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)  # my turn 1: one draw
    return match


def test_a_card_that_draws_on_play_takes_unknown_cards_from_the_deck(effects_client, deck_list_id):
    client = effects_client
    match = at_my_turn_1_going_second(client, deck_list_id)
    my_event(client, match, COCHERA, "card_play")
    total = sum(list_copies(match).values())

    mine = board(client)["mine"]

    deck = mine["deck"]
    assert (deck["draws"], deck["effect_draws"], deck["unknown_in_hand"], deck["in_deck"]) == (1, 1, 2, total - 6)
    assert "Caballero" in [card["name"] for card in mine["hand"]]  # generated: in my hand, not from the deck


def test_a_conditional_effect_does_not_count_until_the_effect_log_shows_it(effects_client, deck_list_id):
    client = effects_client
    match = at_my_turn_1_going_second(client, deck_list_id)
    my_event(client, match, COCHERA, "card_play")

    assert board(client)["mine"]["deck"]["effect_draws"] == 1  # not 3: the 2 of the conditional effect wait


def test_the_record_shows_what_a_play_did_by_its_effects(effects_client, deck_list_id):
    client = effects_client
    match = at_my_turn_1_going_second(client, deck_list_id)
    my_event(client, match, COCHERA, "card_play")

    [played] = client.get("/api/matches/current").json()["events"]

    assert played["effects"] == ["robaste 1", "a tu mano: Caballero"]


def test_a_search_by_name_takes_that_card_and_a_search_by_type_an_unknown_one(effects_client, deck_list_id):
    client = effects_client
    match = at_my_turn_1_going_second(client, deck_list_id)
    my_event(client, match, PHILDAU, "card_play")
    copies = list_copies(match)
    total = sum(copies.values())

    mine = board(client)["mine"]

    assert deck_card(mine["deck"], ZIRCONIA)["copies_left"] == copies[ZIRCONIA] - 1
    assert "Zirconia, Guardia Coronacero" in [card["name"] for card in mine["hand"]]
    assert (mine["deck"]["unknown_in_hand"], mine["deck"]["in_deck"]) == (2, total - 7)


def test_a_generated_card_also_seen_reaching_my_hand_counts_once(effects_client, deck_list_id):
    client = effects_client
    match = at_my_turn_1_going_second(client, deck_list_id)
    my_event(client, match, COCHERA, "card_play")
    my_event(client, match, TOKEN, "card_added")  # live saw the Caballero reach my hand

    hand = board(client)["mine"]["hand"]

    assert next(card for card in hand if card["name"] == "Caballero")["copies"] == 1


def test_banishing_duplicates_leaves_one_copy_of_each_card(effects_client, deck_list_id):
    client = effects_client
    match = at_my_turn_1_going_second(client, deck_list_id)
    my_event(client, match, LANCERA, "card_play")

    deck = board(client)["mine"]["deck"]

    assert {card["copies_left"] for card in deck["cards"]} == {1}


def test_the_deck_names_the_cards_of_my_list_without_data(effects_client, deck_list_id):
    client = effects_client
    at_my_turn_1_going_second(client, deck_list_id)

    without = board(client)["mine"]["deck"]["without_effects"]

    assert "Albert, Sable de Levin" in without
    assert "Cochera Real" not in without
