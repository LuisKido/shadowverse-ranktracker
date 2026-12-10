"""Seam: the detector's matches written to the app through the real HTTP API."""

import pytest

from ranktracker.vision.cards import MatchedCard
from ranktracker.vision.mulligan import DetectedMulligan
from ranktracker.vision.plays import DetectedPlay
from ranktracker.vision.recording import AppRecorder
from ranktracker.vision.timeline import DetectedMatch, DetectedTurn
from ranktracker.vision.versus import Versus, VersusSide
from tests.fakes.latam import SWORDCRAFT_LINK
from tests.matches import start_match

DRAGONCRAFT = 4
FORESTCRAFT = 1
SWORDCRAFT = 2
PHILDAU = 10103110  # in the Swordcraft list
OTOHIME_FAN = 10143210  # Dragoncraft
BRAWLER = 10001110  # neutral
FAIRY = 90011110  # Forestcraft generated card
MAY = 10012110  # Forestcraft
AMALIA = 10123140  # in the Swordcraft list
COCHERA = 10022110
LANCERA = 10122130
ZIRCONIA = 10123130

CARD_CLASSES = {
    PHILDAU: (SWORDCRAFT, False),
    OTOHIME_FAN: (DRAGONCRAFT, False),
    BRAWLER: (0, False),
    FAIRY: (FORESTCRAFT, True),
    MAY: (FORESTCRAFT, False),
}


def mulligan(opening_hand, replacements):
    entry = lambda card_id: MatchedCard(card_id=card_id, name=str(card_id), score=100.0)
    return DetectedMulligan(
        second=5.0,
        opening_hand=[(entry(card_id), kept) for card_id, kept in opening_hand],
        replacements=[entry(card_id) for card_id in replacements],
    )


def detected(turns, plays=(), result=None, turn_order="first", complete=True, end=None, mulligan=None, mulligan_problem=None):
    turns = [DetectedTurn(player=player, number=number, start=start) for player, number, start in turns]
    plays = [
        DetectedPlay(player=entry[0], turn_number=entry[1], card_id=entry[2], name=str(entry[2]), second=entry[3], kind=entry[4] if len(entry) > 4 else "card_play")
        for entry in plays
    ]
    return DetectedMatch(
        start=0.0,
        end=end if end is not None else max([t.start for t in turns] + [p.second for p in plays] + [0.0]),
        complete=complete,
        turn_order=turn_order if complete else None,
        result=result,
        turns=turns,
        plays=plays,
        mulligan=mulligan,
        mulligan_problem=mulligan_problem,
    )


@pytest.fixture
def log():
    return []


@pytest.fixture
def recorder(client, deck_list_id, log):
    return AppRecorder(client, deck_list_id, CARD_CLASSES, log.append)


def current(client):
    return client.get("/api/matches/current").json()


def events(match):
    return [(event["player"], event["turn_number"], event["card_id"]) for event in match["events"]]


def test_the_match_in_progress_is_written_turn_by_turn_as_a_detected_match(client, recorder):
    recorder.sync(
        detected(
            turns=[("me", 1, 10.0), ("opponent", 1, 20.0), ("me", 2, 30.0)],
            plays=[("me", 1, PHILDAU, 12.0), ("opponent", 1, OTOHIME_FAN, 22.0)],
        )
    )

    match = current(client)
    assert match["detected"] is True
    assert match["turn_order"] == "first"
    assert match["current_turn"] == {"player": "me", "number": 2}
    assert events(match) == [("me", 1, PHILDAU), ("opponent", 1, OTOHIME_FAN)]
    assert match["opponent_class_id"] == DRAGONCRAFT


def test_syncing_again_only_appends_what_is_new(client, recorder):
    recorder.sync(detected(turns=[("me", 1, 10.0)], plays=[("me", 1, PHILDAU, 12.0)]))
    recorder.sync(detected(turns=[("me", 1, 10.0)], plays=[("me", 1, PHILDAU, 12.0)]))
    recorder.sync(
        detected(
            turns=[("me", 1, 10.0), ("opponent", 1, 20.0)],
            plays=[("me", 1, PHILDAU, 12.0), ("opponent", 1, BRAWLER, 21.0)],
        )
    )

    match = current(client)
    assert len(match["turns"]) == 2
    assert events(match) == [("me", 1, PHILDAU), ("opponent", 1, BRAWLER)]


def test_nothing_is_written_before_the_first_turn_tells_the_turn_order(client, recorder):
    recorder.sync(detected(turns=[]))

    assert current(client) is None


def test_a_match_whose_mulligan_was_not_seen_is_not_written(client, recorder, log):
    recorder.sync(detected(turns=[("me", 3, 10.0)], complete=False))
    recorder.sync(detected(turns=[("me", 3, 10.0)], complete=False))

    assert current(client) is None
    assert len(log) == 1


def test_a_finished_match_is_closed_with_its_result(client, recorder):
    closed = recorder.sync(detected(turns=[("me", 1, 10.0)], result="win"), finished=True)

    assert current(client) is None
    assert (closed["result"], closed["record_status"], closed["detected"]) == ("win", "complete", True)
    assert closed["closed_at"] is not None


def test_a_finished_match_without_result_is_closed_as_incomplete(client, recorder):
    closed = recorder.sync(detected(turns=[("me", 1, 10.0)]), finished=True)

    assert current(client) is None
    assert (closed["result"], closed["record_status"]) == (None, "incomplete")


def test_a_finished_match_is_written_whole_even_if_never_synced_before(client, recorder):
    closed = recorder.sync(
        detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)], plays=[("me", 1, PHILDAU, 12.0)], result="loss"),
        finished=True,
    )

    assert events(closed) == [("me", 1, PHILDAU)]
    assert closed["result"] == "loss"


def test_turns_advanced_by_hand_are_not_advanced_again(client, recorder):
    recorder.sync(detected(turns=[("me", 1, 10.0)]))
    match_id = current(client)["id"]
    client.post(f"/api/matches/{match_id}/turns/next")

    recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)]))

    assert current(client)["current_turn"] == {"player": "opponent", "number": 1}


def test_a_play_seen_late_for_a_turn_already_left_is_not_recorded_in_the_wrong_turn(client, recorder, log):
    recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)]))

    recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)], plays=[("me", 1, PHILDAU, 12.0)]))

    assert events(current(client)) == []
    assert any("Yo T1" in line for line in log)


def test_neutral_and_generated_cards_do_not_set_the_opponent_class(client, recorder):
    recorder.sync(
        detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)], plays=[("opponent", 1, BRAWLER, 21.0), ("opponent", 1, FAIRY, 22.0)])
    )

    assert current(client)["opponent_class_id"] is None


def test_an_opponent_card_of_another_class_is_reported_and_does_not_change_it(client, recorder, log):
    recorder.sync(
        detected(
            turns=[("me", 1, 10.0), ("opponent", 1, 20.0)],
            plays=[("opponent", 1, OTOHIME_FAN, 21.0), ("opponent", 1, MAY, 22.0)],
        )
    )

    assert current(client)["opponent_class_id"] == DRAGONCRAFT
    assert any("Clase" in line for line in log)


def test_a_match_already_in_progress_in_the_app_is_reported_once_and_left_alone(client, deck_list_id, recorder, log):
    manual = start_match(client, deck_list_id)

    recorder.sync(detected(turns=[("me", 1, 10.0)]))
    recorder.sync(detected(turns=[("me", 1, 10.0)]))

    assert current(client)["id"] == manual["id"]
    assert len(log) == 1


def test_a_match_closed_by_hand_in_the_app_is_no_longer_written(client, recorder, log):
    recorder.sync(detected(turns=[("me", 1, 10.0)]))
    match_id = current(client)["id"]
    client.post(f"/api/matches/{match_id}/close", json={"result": "win", "opponent_class_id": DRAGONCRAFT})

    recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)]))
    closed = recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)], result="win"), finished=True)

    assert current(client) is None
    assert closed is None
    assert any(f"#{match_id}" in line for line in log)


READ_MULLIGAN = mulligan([(PHILDAU, True), (AMALIA, False), (COCHERA, True), (ZIRCONIA, True)], [LANCERA])


def mulligan_of(match):
    m = match["mulligan"]
    return (
        [(card["card_id"], card["kept"]) for card in m["opening_hand"]],
        [card["card_id"] for card in m["replacements"]],
    ) if m else None


def test_the_mulligan_read_is_registered_with_the_match(client, recorder, log):
    recorder.sync(detected(turns=[("me", 1, 10.0)], mulligan=READ_MULLIGAN))

    assert mulligan_of(current(client)) == (
        [(PHILDAU, True), (AMALIA, False), (COCHERA, True), (ZIRCONIA, True)],
        [LANCERA],
    )
    assert any("Mulligan" in line for line in log)


def test_a_mulligan_registered_by_hand_is_not_overwritten(client, recorder):
    recorder.sync(detected(turns=[("me", 1, 10.0)]))
    match_id = current(client)["id"]
    by_hand = {"opening_hand": [{"card_id": c, "kept": True} for c in (AMALIA, AMALIA, PHILDAU, COCHERA)], "replacements": []}
    client.put(f"/api/matches/{match_id}/mulligan", json=by_hand)

    recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)], mulligan=READ_MULLIGAN))

    assert mulligan_of(current(client))[0] == [(AMALIA, True), (AMALIA, True), (PHILDAU, True), (COCHERA, True)]


def test_the_mulligan_is_sent_once_so_a_correction_by_hand_wins(client, recorder):
    recorder.sync(detected(turns=[("me", 1, 10.0)], mulligan=READ_MULLIGAN))
    match_id = current(client)["id"]
    corrected = {"opening_hand": [{"card_id": c, "kept": True} for c in (AMALIA, AMALIA, PHILDAU, COCHERA)], "replacements": []}
    client.put(f"/api/matches/{match_id}/mulligan", json=corrected)

    recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)], mulligan=READ_MULLIGAN))

    assert mulligan_of(current(client))[0] == [(AMALIA, True), (AMALIA, True), (PHILDAU, True), (COCHERA, True)]


def test_a_mulligan_not_read_is_reported_once_to_register_by_hand(client, recorder, log):
    recorder.sync(detected(turns=[("me", 1, 10.0)]))
    recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)]))

    assert [line for line in log if "Mulligan" in line] == [
        "No pude leer el Mulligan: regístralo a mano en la app."
    ]


def test_a_mulligan_not_read_says_what_was_missing(client, recorder, log):
    recorder.sync(detected(turns=[("me", 1, 10.0)], mulligan_problem="no alcancé a leer el Reemplazo de Amalia (Carta 2)"))

    assert [line for line in log if "Mulligan" in line] == [
        "No pude leer el Mulligan: no alcancé a leer el Reemplazo de Amalia (Carta 2). Regístralo a mano en la app."
    ]


def test_a_mulligan_with_a_card_outside_the_list_is_reported(client, recorder, log):
    recorder.sync(detected(turns=[("me", 1, 10.0)], mulligan=mulligan([(PHILDAU, True), (MAY, True), (COCHERA, True), (AMALIA, True)], [])))

    assert current(client)["mulligan"] is None
    assert any(line.startswith("No pude registrar el Mulligan") for line in log)


def test_without_a_fixed_list_each_match_uses_the_list_chosen_in_the_app_when_it_starts(client, deck_list_id, log):
    chosen = [deck_list_id]
    recorder = AppRecorder(client, lambda: chosen[0], CARD_CLASSES, log.append)

    recorder.sync(detected(turns=[("me", 1, 10.0)], result="win"), finished=True)
    other = client.post("/api/decks", json={"name": "Otro Sword", "link": SWORDCRAFT_LINK}).json()["current_list"]["id"]
    chosen[0] = other
    second = detected(turns=[("me", 1, 10.0)])
    second = DetectedMatch(**{**second.__dict__, "start": 100.0})
    recorder.sync(second)

    assert current(client)["deck_list"]["id"] == other
    assert any("Otro Sword" in line for line in log)


def test_with_no_list_chosen_in_the_app_the_match_is_not_written(client, log):
    recorder = AppRecorder(client, lambda: None, CARD_CLASSES, log.append)

    recorder.sync(detected(turns=[("me", 1, 10.0)]))
    recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)]))

    assert current(client) is None
    assert log == ["No sé con qué Mazo juegas: elígelo en la app (Nueva Partida) y empieza otra Partida."]


def test_a_mulligan_the_app_rejected_is_sent_again_once_the_deck_is_corrected(client, recorder, log):
    """E.g. recorded with the wrong deck: once the player fixes the deck, it gets in."""
    other_deck = mulligan([(PHILDAU, True), (MAY, True), (COCHERA, True), (AMALIA, True)], [])
    recorder.sync(detected(turns=[("me", 1, 10.0)], mulligan=other_deck))
    recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)], mulligan=other_deck))
    assert current(client)["mulligan"] is None
    assert len([line for line in log if line.startswith("No pude registrar el Mulligan")]) == 1

    recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)], mulligan=READ_MULLIGAN))

    assert mulligan_of(current(client))[1] == [LANCERA]


def test_a_card_added_to_my_hand_is_recorded_as_such_without_warnings(client, recorder, log):
    """Even outside my list and in the opponent's turn: it does not teach their class."""
    recorder.sync(detected(turns=[("me", 1, 10.0), ("opponent", 1, 20.0)], plays=[("opponent", 1, FAIRY, 21.0, "card_added"), ("opponent", 1, MAY, 22.0, "card_added")]))

    match = current(client)
    assert [(event["player"], event["kind"]) for event in match["events"]] == [("opponent", "card_added")] * 2
    assert match["opponent_class_id"] is None
    assert not any("Aviso" in entry for entry in log)


def test_a_card_of_the_opponents_class_seen_on_its_way_to_a_hand_went_to_theirs(client, recorder, log):
    """Live, the opponent's additions can show up where mine do (2026-12-09: their
    Esqueleto and Alas del Deseo). With their class known and different from my deck's,
    a card of their class went to their hand, and is recorded as such."""
    recorder.sync(detected(
        turns=[("me", 1, 10.0), ("opponent", 1, 20.0)],
        plays=[
            ("opponent", 1, MAY, 21.0),
            ("opponent", 1, FAIRY, 22.0, "card_added"),
            ("opponent", 1, PHILDAU, 23.0, "card_added"),
            ("opponent", 1, BRAWLER, 24.0, "card_added"),
        ],
    ))

    added = [(event["card_id"], event["kind"]) for event in current(client)["events"] if event["kind"] != "card_play"]
    assert added == [(FAIRY, "opponent_card_added"), (PHILDAU, "card_added"), (BRAWLER, "card_added")]
    assert f"{FAIRY} fue a la mano del Rival (es de su Clase): la registro así." in log


def matched(*card_ids):
    return [MatchedCard(card_id=card_id, name=str(card_id), score=100.0) for card_id in card_ids]


def test_the_cards_dealt_are_shown_in_the_app_while_choosing_the_mulligan(client, recorder, log, deck_list_id):
    recorder.deal(matched(PHILDAU, AMALIA, COCHERA, ZIRCONIA))
    recorder.deal(matched(PHILDAU, AMALIA, COCHERA, ZIRCONIA))  # the same hand: sent once

    shown = client.get("/api/live/mulligan").json()
    assert shown["deck_list_id"] == deck_list_id
    assert [card["card_id"] for card in shown["cards"]] == [PHILDAU, AMALIA, COCHERA, ZIRCONIA]
    assert len([line for line in log if "Mulligan en la app" in line]) == 1


def test_cards_dealt_the_app_rejects_are_reported_once(client, recorder, log):
    recorder.deal(matched(PHILDAU, AMALIA, COCHERA, MAY))
    recorder.deal(matched(PHILDAU, AMALIA, COCHERA, MAY))

    assert client.get("/api/live/mulligan").json() is None
    assert len([line for line in log if "No pude mostrar el Mulligan" in line]) == 1


FIELD = {"opponent_leader": 18, "my_leader": 20, "opponent": [], "me": [{"name": "Caballero", "attack": 2, "defense": 2}]}


def test_each_field_live_publishes_is_shown_in_the_app(client, recorder, log, deck_list_id):
    """Every one goes: an unchanged field sent again says live is still running."""
    client.post("/api/matches", json={"deck_list_id": deck_list_id, "turn_order": "first", "detected": True})
    sent = []
    original_put = client.put

    def counting_put(url, json=None):
        sent.append(url)
        return original_put(url, json=json)

    client.put = counting_put
    recorder.field(FIELD)
    recorder.field(FIELD)

    assert sent == ["/api/live/field", "/api/live/field"]
    assert client.get("/api/live/board").json()["field"]["opponent_leader"] == 18


def test_a_card_with_fusion_seen_enlarged_is_sent_as_seen_so_the_app_checks_it(client, recorder):
    artefacto = 90072110  # Artefacto Atacante: a follower with Fusion
    recorder.sync(detected(turns=[("me", 1, 10.0)], plays=[("me", 1, artefacto, 12.0)]))

    [event] = current(client)["events"]
    assert event["fusion"] == "unconfirmed"  # no field from live in this test: it cannot be told


def test_attacks_and_destroyed_followers_live_deduces_are_recorded_in_the_turn_in_progress(client, recorder):
    from ranktracker.vision.field_watch import CombatEvent

    recorder.sync(detected(turns=[("me", 1, 10.0)]))

    recorder.combat(CombatEvent("attack", PHILDAU, "Phildau", other_card_id=OTOHIME_FAN, other_name="Fan"))
    recorder.combat(CombatEvent("opponent_destroyed", OTOHIME_FAN, "Fan", other_card_id=PHILDAU, other_name="Phildau"))

    assert [(event["kind"], event["card_id"], event["other_card_id"], event["turn_number"]) for event in current(client)["events"]] == [
        ("attack", PHILDAU, OTOHIME_FAN, 1),
        ("opponent_destroyed", OTOHIME_FAN, PHILDAU, 1),
    ]


def test_an_attack_with_no_match_in_the_app_is_only_written(client, recorder, log):
    from ranktracker.vision.field_watch import CombatEvent

    recorder.combat(CombatEvent("attack", PHILDAU, "Phildau", at_leader=True))

    assert any("no registro" in line for line in log)


def test_a_combat_event_is_recorded_in_the_turn_it_happened_in_even_once_the_next_began(client, recorder):
    from ranktracker.vision.field_watch import CombatEvent

    recorder.sync(detected(turns=[("opponent", 1, 10.0), ("me", 1, 20.0)], turn_order="second"))

    recorder.combat(CombatEvent("attack", OTOHIME_FAN, "Fan", at_leader=True, player="opponent"))
    recorder.combat(CombatEvent("opponent_destroyed", OTOHIME_FAN, "Fan", player="me"))

    assert [(event["kind"], event["player"], event["turn_number"]) for event in current(client)["events"]] == [
        ("attack", "opponent", 1),
        ("opponent_destroyed", "me", 1),
    ]


def test_my_hand_live_reads_is_shown_in_the_app(client, recorder, deck_list_id):
    recorder.sync(detected(turns=[("me", 1, 10.0)]))

    recorder.hand({"count": 1, "my_turn": True, "cards": [{"card_id": PHILDAU, "cost": 2, "doubtful": False}]})

    mine = client.get("/api/live/board").json()["mine"]
    assert (mine["hand_read"], [card["base_card_id"] for card in mine["hand"]]) == (True, [PHILDAU])


def test_my_hand_is_looked_for_among_the_cards_of_the_list_of_the_match_in_the_app(client, recorder):
    assert recorder.my_list() == []  # no match yet

    recorder.sync(detected(turns=[("me", 1, 10.0)]))

    assert {PHILDAU, AMALIA, COCHERA} <= set(recorder.my_list())


KENNN = Versus(VersusSide("Kido", 15911), VersusSide("Kennn", 8279))


def players(match):
    return match["opponent_name"], match["opponent_points"], match["my_points"]


def test_the_vs_screen_seen_just_before_the_match_names_its_players(client, recorder):
    """Ticket 32: the VS screen shows ~2 s before the mulligan."""
    recorder.versus(-8.0, KENNN)
    recorder.sync(detected(turns=[("me", 1, 10.0)]))

    assert players(current(client)) == ("Kennn", 8279, 15911)


def test_a_vs_screen_long_before_the_match_was_of_another_match(client, recorder):
    """live missed this match's VS screen: the last one seen is not this opponent."""
    recorder.versus(-300.0, KENNN)
    recorder.sync(detected(turns=[("me", 1, 10.0)]))

    assert players(current(client)) == (None, None, None)


def test_without_the_vs_screen_the_match_has_no_players(client, recorder):
    recorder.sync(detected(turns=[("me", 1, 10.0)]))

    assert players(current(client)) == (None, None, None)


def test_a_vs_screen_whose_names_were_not_read_still_gives_the_points(client, recorder):
    recorder.versus(-8.0, Versus(VersusSide(None, 15911), VersusSide(None, 8279)))
    recorder.sync(detected(turns=[("me", 1, 10.0)]))

    assert players(current(client)) == (None, 8279, 15911)
