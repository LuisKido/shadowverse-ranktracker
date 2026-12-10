"""Seam: the live loop, fed by any frame source (window capture or a paced video)."""

import numpy as np

from ranktracker.vision.card_reader import CardSighting
from ranktracker.vision.cards import MatchedCard
from ranktracker.vision.detector import MatchDetector
from ranktracker.vision.live import FrameHistory, choose_deck, follow
from ranktracker.vision.screen import ScreenState

S = ScreenState
APOLLO = MatchedCard(card_id=10102110, name="Apolo, Emisario del Cielo", score=100.0)


class FakeClassifier:
    def classify(self, frame):
        return frame[0]


class FakeCardReader:
    def see(self, frame):
        return CardSighting(play=frame[1])

    def read_target_panel(self, frame):
        return frame[1]


def test_follow_prints_events_as_they_happen_and_a_summary_when_a_match_ends():
    frames = [
        (0.0, (S.MULLIGAN, None)),
        (1.0, (S.MY_TURN, None)),
        (2.0, (S.MY_TURN, APOLLO)),
        (3.0, (S.OPPONENT_TURN, None)),
        (4.0, (S.VICTORY, None)),
        (5.0, (S.UNKNOWN, None)),
    ]
    printed = []

    follow(frames, MatchDetector(FakeClassifier(), FakeCardReader()), printed.append)

    assert printed == [
        "00:00 Partida nueva",
        "00:01 Yo T1 (vas Primero)",
        f"00:02   {APOLLO.name}",
        "00:03 Rival T1",
        "00:04 Victoria",
        "\nPartida 1: 00:00 - 00:04 | Primero | Victoria | 2 Turnos | 1 Carta jugada\n"
        "  00:01 Yo T1\n"
        f"    00:02 {APOLLO.name}\n"
        "  00:03 Rival T1\n",
    ]


def test_follow_reports_a_second_match_as_new_and_numbers_its_summary():
    frames = [
        (0.0, (S.MULLIGAN, None)),
        (1.0, (S.MY_TURN, None)),
        (2.0, (S.VICTORY, None)),
        (100.0, (S.MULLIGAN, None)),
        (101.0, (S.OPPONENT_TURN, None)),
        (102.0, (S.DEFEAT, None)),
    ]
    printed = []

    follow(frames, MatchDetector(FakeClassifier(), None), printed.append)

    assert printed[-3:] == [
        "01:41 Rival T1 (vas Segundo)",
        "01:42 Derrota",
        "\nPartida 2: 01:40 - 01:42 | Segundo | Derrota | 1 Turno\n  01:41 Rival T1\n",
    ]
    assert "01:40 Partida nueva" in printed


def test_frame_history_keeps_only_the_last_seconds_and_saves_them(tmp_path):
    history = FrameHistory(seconds=2.0)
    for second in [0.0, 1.0, 2.0, 3.0, 3.5]:
        history.add(second, np.full((36, 64, 3), int(second * 10), dtype=np.uint8))

    saved = history.save(tmp_path / "capture")

    assert sorted(path.name for path in saved) == ["00m02.00s.jpg", "00m03.00s.jpg", "00m03.50s.jpg"]
    assert all(path.exists() for path in saved)


def test_follow_hands_the_match_in_progress_and_each_finished_match_to_the_recorder():
    frames = [
        (0.0, (S.MULLIGAN, None)),
        (1.0, (S.MY_TURN, None)),
        (2.0, (S.VICTORY, None)),
        (3.0, (S.UNKNOWN, None)),
    ]
    synced = []

    follow(
        frames,
        MatchDetector(FakeClassifier(), None),
        lambda line: None,
        record=lambda match, finished: synced.append((len(match.turns), match.result, finished)),
    )

    assert synced == [(1, None, False), (1, "win", True)]


def test_follow_shows_each_frame_and_its_screen_to_the_field_watcher():
    frames = [(0.0, (S.MULLIGAN, None)), (1.0, (S.MY_TURN, None))]
    watched = []

    follow(
        frames,
        MatchDetector(FakeClassifier(), None),
        lambda line: None,
        watch=lambda second, frame, state: watched.append((second, state)),
    )

    assert watched == [(0.0, S.MULLIGAN), (1.0, S.MY_TURN)]


DECKS = [
    {"name": "Prueba Sword", "class_id": 2, "current_list": {"id": 1}},
    {"name": "Princesa Haven", "class_id": 6, "current_list": {"id": 4}},
    {"name": "Princesa Abyss", "class_id": 5, "current_list": {"id": 6}},
]


def test_a_deck_is_chosen_by_part_of_its_name_ignoring_case_and_accents():
    assert choose_deck(DECKS, "haven")["current_list"]["id"] == 4
    assert choose_deck(DECKS, "PRUEBA")["current_list"]["id"] == 1


def test_a_deck_named_exactly_like_the_query_wins_over_others_that_contain_it():
    decks = DECKS + [{"name": "Imperial(3)", "class_id": 2, "current_list": {"id": 2}}, {"name": "Imperial", "class_id": 2, "current_list": {"id": 3}}]

    assert choose_deck(decks, "imperial")["current_list"]["id"] == 3


def test_no_deck_is_chosen_when_the_name_matches_none_or_several():
    assert choose_deck(DECKS, "princesa") is None
    assert choose_deck(DECKS, "rune") is None


class FakeMulliganReader:
    def read(self, frame):
        return frame[2] if len(frame) > 2 else ((None,) * 4, (None,) * 4)


def test_follow_hands_the_cards_dealt_to_the_recorder_while_choosing_the_mulligan():
    hand = tuple(MatchedCard(card_id=card_id, name=str(card_id), score=100.0) for card_id in (1, 2, 3, 4))
    frames = [
        (0.0, (S.MULLIGAN, None, (hand, (None,) * 4))),
        (1.0, (S.MULLIGAN, None, (hand, (None,) * 4))),
        (2.0, (S.MY_TURN, None)),
    ]
    dealt = []

    follow(
        frames,
        MatchDetector(FakeClassifier(), FakeCardReader(), mulligan_reader=FakeMulliganReader()),
        lambda line: None,
        deal=lambda cards: dealt.append([card.card_id for card in cards]),
    )

    assert dealt == [[1, 2, 3, 4], [1, 2, 3, 4]]


def test_the_cards_each_side_played_in_the_match_in_progress_are_where_its_followers_are_looked_for_first():
    from ranktracker.vision.live import played_by_side
    from ranktracker.vision.plays import DetectedPlay
    from ranktracker.vision.timeline import DetectedMatch

    plays = [
        DetectedPlay("opponent", 1, 10, "a", 5.0),
        DetectedPlay("me", 1, 20, "b", 9.0),
        DetectedPlay("me", 2, 30, "c", 15.0, kind="card_added"),  # only reached my hand
        DetectedPlay("opponent", 2, 11, "d", 20.0),
    ]
    old = DetectedMatch(0.0, 1.0, True, "first", "win", [], [DetectedPlay("me", 1, 99, "old", 0.5)])
    current = DetectedMatch(2.0, 30.0, True, "first", None, [], plays)

    assert played_by_side([old, current]) == {"me": (20,), "opponent": (10, 11)}
    assert played_by_side([]) == {"me": (), "opponent": ()}


def test_only_the_latest_saved_captures_are_kept(tmp_path):
    from ranktracker.vision.live import prune_captures

    dated = [f"2026-12-0{day} 22-0{minute}-00" for day in (8, 9) for minute in (1, 2, 3)]
    for name in [*dated, "05-jugada-del-rival", "99-otros"]:
        (tmp_path / name).mkdir()
        (tmp_path / name / "00m01.00s.jpg").write_bytes(b"jpg")

    removed = prune_captures(tmp_path, keep=4)

    assert sorted(path.name for path in removed) == dated[:2]
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted([*dated[2:], "05-jugada-del-rival", "99-otros"])
