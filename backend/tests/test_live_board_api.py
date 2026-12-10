"""Seam 1: the live board of the match in progress (ticket 12 of phase 2): the field
as live reads it, what the opponent tends to play on their next turn, and my cards
that go with winning on my turn."""

import math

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


def test_the_board_shows_what_the_opponent_tends_to_play_in_the_phase_of_their_next_turn(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(2, OTOHIME_FAN), (3, PYROMORPH)])
    rival(client, deck_list_id, "loss", plays=[(2, OTOHIME_FAN), (3, PYROMORPH)])
    rival(client, deck_list_id, "loss", plays=[(1, OTOHIME_FAN), (2, PYROMORPH), (5, OTOHIME_FAN)])
    rival(client, deck_list_id, "win")  # closed before their first turn: never reached a phase
    match = start(client, deck_list_id)
    next_turn(client, match)  # their turn 1
    opponent_plays(client, match, OTOHIME_FAN)
    facing_dragoncraft(client, match)
    next_turn(client, match)  # my turn 2: their next turn is their 2nd

    opponent = board(client)["opponent"]

    assert (opponent["opponent_class_id"], opponent["turn_number"], opponent["phase"], opponent["play_points"]) == (DRAGONCRAFT, 2, "early", 3)
    assert (opponent["matches"]["n"], opponent["reached"], opponent["tag"]) == (4, 3, None)
    plays = [(entry["base_card_id"], entry["seen_in_phase"], entry["share"], entry["played_this_match"]) for entry in opponent["plays"]]
    assert plays == [(OTOHIME_FAN, 3, pytest.approx(1.0), True), (PYROMORPH, 3, pytest.approx(1.0), False)]  # cheapest first on a tie


def test_the_opponents_likely_plays_are_only_what_they_can_pay(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(1, OTOHIME_FAN), (2, PYROMORPH)])
    match = start(client, deck_list_id, turn_order="second")  # their turn 1, going first: 1 PP
    facing_dragoncraft(client, match)

    opponent = board(client)["opponent"]

    assert (opponent["turn_number"], opponent["play_points"]) == (1, 1)
    assert [entry["base_card_id"] for entry in opponent["plays"]] == [OTOHIME_FAN]  # Pyromorph costs 2


def test_late_in_the_match_the_opponents_plays_come_from_every_late_turn(client, deck_list_id):
    rival(client, deck_list_id, "win", plays=[(7, OTOHIME_FAN)])
    rival(client, deck_list_id, "loss", plays=[(9, OTOHIME_FAN), (8, PYROMORPH)])
    match = start(client, deck_list_id)
    for _ in range(33):
        next_turn(client, match)  # their turn 17
    facing_dragoncraft(client, match)

    opponent = board(client)["opponent"]

    assert (opponent["turn_number"], opponent["phase"], opponent["reached"]) == (17, "late", 2)
    assert [(entry["base_card_id"], entry["seen_in_phase"]) for entry in opponent["plays"]] == [(OTOHIME_FAN, 2), (PYROMORPH, 1)]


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
    assert (phildau["played_then"]["n"], phildau["played_then"]["wins"]) == (20, 15)
    assert phildau["suggestion"] == "play"
    albert = next(card for card in mine["hand"] if card["base_card_id"] == ALBERT)
    assert (albert["played_then"], albert["suggestion"]) == (None, "few_data")  # never played early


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


def test_a_card_i_cannot_hold_is_not_among_the_ones_i_can_pay(client, deck_list_id):
    """The card I drew on turn 2 was the Cochera I played: my whole hand is known, so I
    hold none of the rest."""
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, ALBERT, LANCERA], returned=[ZIRCONIA], replacements=[AMALIA])
    next_turn(client, match)
    next_turn(client, match)  # my turn 2: one card drawn
    my_event(client, match, COCHERA, "card_play")

    mine = board(client)["mine"]

    assert mine["deck"]["unknown_in_hand"] == 0
    assert mine["playable"] == []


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


def chance_in_hand(unseen, copies, unknown):
    """At least one of `copies` among `unknown` cards taken from `unseen`, without replacement."""
    return 1 - math.comb(unseen - copies, unknown) / math.comb(unseen, unknown)


def test_each_card_left_says_how_likely_i_hold_one_among_the_unknown_cards_in_my_hand(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    for _ in range(6):
        next_turn(client, match)  # my turn 4: going first, three draws I do not know
    copies = list_copies(match)
    unseen = sum(copies.values()) - 4

    deck = board(client)["mine"]["deck"]

    assert deck["unknown_in_hand"] == 3
    zirconia = deck_card(deck, ZIRCONIA)
    assert zirconia["hand_chance"] == pytest.approx(chance_in_hand(unseen, copies[ZIRCONIA], 3))
    assert zirconia["draw_chance"] == pytest.approx(copies[ZIRCONIA] / unseen)


def test_with_no_unknown_cards_in_my_hand_i_hold_none_of_the_deck(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])  # my turn 1: no draw

    deck = board(client)["mine"]["deck"]

    assert deck["unknown_in_hand"] == 0
    assert {card["hand_chance"] for card in deck["cards"]} == {0.0}


def test_the_cards_i_can_pay_carry_the_chance_i_hold_one_and_of_drawing_one_next(client, deck_list_id):
    history(client, deck_list_id)
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)
    next_turn(client, match)  # my turn 2

    mine = board(client)["mine"]

    assert mine["playable"]
    for card in mine["playable"]:
        left = deck_card(mine["deck"], card["base_card_id"])
        assert (card["hand_chance"], card["draw_chance"]) == (left["hand_chance"], left["draw_chance"])
    assert {(card["hand_chance"], card["draw_chance"]) for card in mine["hand"]} == {(None, None)}  # known: no chance


def test_my_cards_compare_by_the_phase_of_my_turn(client, deck_list_id):
    history(client, deck_list_id)  # Phildau on my turn 2
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    for _ in range(4):
        next_turn(client, match)  # my turn 3: still early

    mine = board(client)["mine"]

    assert mine["phase"] == "early"
    phildau = next(card for card in mine["hand"] if card["base_card_id"] == PHILDAU)
    assert (phildau["played_then"]["n"], phildau["played_then"]["wins"], phildau["suggestion"]) == (20, 15, "play")


def plan_of(plan):
    return ([card["base_card_id"] for card in plan["cards"]], plan["play_points"])


def test_the_plan_is_what_i_usually_play_on_this_turn_with_this_deck(client, deck_list_id):
    history(client, deck_list_id)  # on my turn 2: Phildau in 20 matches (15 won); Amalia, unpayable, in 10 (2 won)
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)
    next_turn(client, match)  # my turn 2

    mine = board(client)["mine"]

    assert (mine["plans_source"], mine["plans_of"]) == ("turn", 30)
    assert [(plan_of(plan), plan["times"], plan["wins"], plan["chance"]) for plan in mine["plans"]] == [
        (([PHILDAU], 2), 20, 15, 1.0),
        (([], 0), 10, 2, 1.0),  # Amalia does not count: I could not pay it, so I played nothing
    ]
    assert mine["plans"][0]["cards"][0]["known"] is True


def test_a_usual_play_with_a_card_i_may_hold_shows_the_chance_i_hold_it(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="first")
    drawn = cheap_card_outside(match, {PHILDAU, COCHERA, LANCERA, ALBERT})
    client.post(f"/api/matches/{match['id']}/close", json={"result": "win", "opponent_class_id": DRAGONCRAFT, "record_status": "invalid"})
    for result in ["win", "win", "win", "loss", "loss"]:
        play(client, deck_list_id, result, [(2, drawn)])
    play(client, deck_list_id, "win", [(2, PHILDAU)])
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)
    next_turn(client, match)  # my turn 2: one card drawn I do not know

    mine = board(client)["mine"]
    plans = mine["plans"]

    assert [plan_of(plan)[0] for plan in plans] == [[PHILDAU], [drawn]]  # what I can play for sure first
    maybe = plans[1]
    assert (maybe["times"], maybe["wins"], maybe["cards"][0]["known"]) == (5, 3, False)
    assert maybe["chance"] == pytest.approx(deck_card(mine["deck"], drawn)["hand_chance"])


def test_a_usual_play_i_cannot_hold_is_left_out_and_then_the_plan_goes_by_cost(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="second")
    drawn = cheap_card_outside(match, {PHILDAU, COCHERA, LANCERA, ALBERT})
    client.post(f"/api/matches/{match['id']}/close", json={"result": "win", "opponent_class_id": DRAGONCRAFT, "record_status": "invalid"})
    for _ in range(5):
        play(client, deck_list_id, "win", [(1, drawn)], turn_order="second")
    match = start(client, deck_list_id, turn_order="second")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)  # my turn 1, going second: one card drawn...
    my_event(client, match, drawn, "card_play")  # ...and played: no unknown card left in my hand

    mine = board(client)["mine"]

    assert mine["deck"]["unknown_in_hand"] == 0
    assert mine["plans_source"] == "cost"
    assert drawn not in {card["base_card_id"] for plan in mine["plans"] for card in plan["cards"]}
    assert mine["plans"] and all(plan["times"] is None for plan in mine["plans"])


def test_with_few_matches_on_this_turn_the_plan_comes_from_my_turns_of_the_phase(client, deck_list_id):
    for result in ["win", "loss"]:
        play(client, deck_list_id, result, [(2, COCHERA), (3, PHILDAU)])
    for result in ["win", "win", "loss"]:
        play(client, deck_list_id, result, [(2, COCHERA)])
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    for _ in range(4):
        next_turn(client, match)  # my turn 3: only 2 matches got here

    mine = board(client)["mine"]

    assert mine["plans_source"] == "phase"
    assert [(plan_of(plan)[0], plan["times"], plan["wins"]) for plan in mine["plans"]] == [([COCHERA], 5, 3), ([PHILDAU], 2, 1)]


def test_the_pp_plan_combines_cards_to_spend_the_play_points(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    for _ in range(6):
        next_turn(client, match)  # my turn 4: 4 PP

    known = board(client)["mine"]["plans"][0]

    assert known["play_points"] == 4
    assert len(known["cards"]) == 2 and {card["cost"] for card in known["cards"]} == {2}


def test_the_pp_plan_fits_the_free_places_on_my_field(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    for _ in range(6):
        next_turn(client, match)  # my turn 4: 4 PP
    follower = {"name": None, "attack": 1, "defense": 1}
    client.put("/api/live/field", json={**FIELD, "me": [follower] * 4})  # one place left

    plans = board(client)["mine"]["plans"]

    assert plan_of(plans[0])[1] == 2  # two followers of 2 do not fit
    assert all(len(plan["cards"]) == 1 for plan in plans)
    client.put("/api/live/field", json={**FIELD, "me": [follower] * 5})
    assert board(client)["mine"]["plans"] == []  # no place for a follower


def test_the_pp_plan_may_add_one_card_i_may_hold_when_it_spends_more(client, deck_list_id):
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    for _ in range(6):
        next_turn(client, match)  # my turn 4: 4 PP, three cards drawn I do not know
    client.put("/api/live/field", json={**FIELD, "me": [{"name": None, "attack": 1, "defense": 1}] * 4})

    mine = board(client)["mine"]
    known, *maybe = mine["plans"]

    assert plan_of(known) == (plan_of(known)[0], 2)
    assert 1 <= len(maybe) <= 2
    for plan in maybe:
        assert plan["play_points"] > 2
        [card] = [card for card in plan["cards"] if not card["known"]]
        assert plan["chance"] == pytest.approx(deck_card(mine["deck"], card["base_card_id"])["hand_chance"])
    assert ZIRCONIA in {card["base_card_id"] for plan in maybe for card in plan["cards"]}  # returned: back in the deck, costs 4


def my_card(mine, base):
    return next(card for card in mine["hand"] if card["base_card_id"] == base)


def test_a_card_scores_the_points_it_wins_above_normal_on_this_very_turn(client, deck_list_id):
    """Ticket 30. Phildau on my turn 2 wins 15 of 20, Cochera 2 of 10; decks that carry
    them win 17 of 30. Adjusted: Phildau (15 + 10 x 17/30) / 30 = 68.9 %, +12 points;
    Cochera (2 + 10 x 17/30) / 20 = 38.3 %, -18 points."""
    for result in ["win"] * 15 + ["loss"] * 5:
        play(client, deck_list_id, result, [(2, PHILDAU)])
    for result in ["win"] * 2 + ["loss"] * 8:
        play(client, deck_list_id, result, [(2, COCHERA)])
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)
    next_turn(client, match)  # my turn 2

    mine = board(client)["mine"]

    phildau, cochera, albert = (my_card(mine, base) for base in (PHILDAU, COCHERA, ALBERT))
    assert (phildau["scope"], phildau["played_then"]["n"], phildau["score"], phildau["suggestion"]) == ("turn", 20, 12, "play")
    assert (cochera["scope"], cochera["played_then"]["n"], cochera["score"], cochera["suggestion"]) == ("turn", 10, -18, "lean_hold")
    assert (albert["played_then"], albert["score"]) == (None, None)  # never played


def test_with_fewer_than_five_matches_on_the_turn_a_card_scores_by_its_phase(client, deck_list_id):
    """Phildau on my turn 2 in 4 matches (all won), on my turn 3 in 20 (10 won)."""
    for _ in range(4):
        play(client, deck_list_id, "win", [(2, PHILDAU)])
    for result in ["win"] * 10 + ["loss"] * 10:
        play(client, deck_list_id, result, [(3, PHILDAU)])
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)
    next_turn(client, match)  # my turn 2

    phildau = my_card(board(client)["mine"], PHILDAU)

    # Early phase: 24 matches, 14 won, against 14 of 24 for the deck: no difference.
    assert (phildau["scope"], phildau["played_then"]["n"], phildau["played_then"]["wins"], phildau["score"]) == ("phase", 24, 14, 0)


def test_a_card_played_in_fewer_than_three_matches_has_no_score_and_no_leaning(client, deck_list_id):
    """Ticket 31. With 8 wins of 9, the one match with Phildau, lost, would put it at
    (0 + 10 x 8/9) / 11 = 81 %, 8 points under the deck: one match is not a leaning."""
    for _ in range(8):
        play(client, deck_list_id, "win")
    play(client, deck_list_id, "loss", [(2, PHILDAU)])
    match = start(client, deck_list_id, turn_order="first")
    mulligan(client, match, kept=[PHILDAU, COCHERA, LANCERA], returned=[ZIRCONIA], replacements=[ALBERT])
    next_turn(client, match)
    next_turn(client, match)  # my turn 2

    phildau = my_card(board(client)["mine"], PHILDAU)

    assert (phildau["played_then"]["n"], phildau["suggestion"], phildau["score"]) == (1, "few_data", None)


def against(client, deck_list_id, name, result, record_status="complete"):
    """A finished match against the player `name`, as live records it after the VS screen."""
    body = {"deck_list_id": deck_list_id, "turn_order": "first", "detected": True, "opponent_name": name}
    match = client.post("/api/matches", json=body).json()
    close = {"result": result, "opponent_class_id": DRAGONCRAFT, "record_status": record_status}
    assert client.post(f"/api/matches/{match['id']}/close", json=close).status_code == 200


def test_the_board_shows_the_opponent_from_the_vs_screen_and_how_i_did_against_them(client, deck_list_id):
    """Ticket 32: the same name, ignoring case, is the same opponent; matches with errors
    (invalid) do not count, nor matches against someone else."""
    against(client, deck_list_id, "Kennn", "win")
    against(client, deck_list_id, "KENNN ", "win")
    against(client, deck_list_id, "kennn", "loss")
    against(client, deck_list_id, "Kennn", "loss", record_status="invalid")
    against(client, deck_list_id, "Kido", "loss")
    body = {"deck_list_id": deck_list_id, "turn_order": "first", "detected": True, "opponent_name": "Kennn", "opponent_points": 8279, "my_points": 15911}
    client.post("/api/matches", json=body)

    assert board(client)["rival"] == {"name": "Kennn", "points": 8279, "my_points": 15911, "wins": 2, "losses": 1}


def test_a_first_meeting_has_no_history(client, deck_list_id):
    body = {"deck_list_id": deck_list_id, "turn_order": "first", "detected": True, "opponent_name": "Kennn"}
    client.post("/api/matches", json=body)

    assert board(client)["rival"] == {"name": "Kennn", "points": None, "my_points": None, "wins": 0, "losses": 0}


def test_without_the_vs_screen_there_is_no_rival_on_the_board(client, deck_list_id):
    start(client, deck_list_id)

    assert board(client)["rival"] is None
