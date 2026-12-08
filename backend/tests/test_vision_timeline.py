"""Seam: the screen-state timeline of a recording -> the matches it contains.

Pure logic, driven by synthetic sequences of (second, screen state)."""

from ranktracker.vision.screen import ScreenState
from ranktracker.vision.timeline import DetectedTurn, build_matches

MULLIGAN = ScreenState.MULLIGAN
MINE = ScreenState.MY_TURN
THEIRS = ScreenState.OPPONENT_TURN
WIN = ScreenState.VICTORY
LOSS = ScreenState.DEFEAT
UNKNOWN = ScreenState.UNKNOWN


def timeline(*states: ScreenState, start: float = 0.0, step: float = 1.0):
    return [(start + i * step, state) for i, state in enumerate(states)]


def test_a_match_going_first_alternates_turns_from_me_and_ends_in_its_result():
    (match,) = build_matches(timeline(MULLIGAN, MINE, MINE, THEIRS, THEIRS, MINE, WIN, WIN))

    assert match.turn_order == "first"
    assert match.result == "win"
    assert match.complete
    assert match.start == 0.0
    assert match.end == 6.0
    assert match.turns == [
        DetectedTurn(player="me", number=1, start=1.0),
        DetectedTurn(player="opponent", number=1, start=3.0),
        DetectedTurn(player="me", number=2, start=5.0),
    ]


def test_a_match_going_second_starts_with_the_opponent():
    (match,) = build_matches(timeline(MULLIGAN, THEIRS, MINE, THEIRS, LOSS))

    assert match.turn_order == "second"
    assert match.result == "loss"
    assert [(t.player, t.number) for t in match.turns] == [("opponent", 1), ("me", 1), ("opponent", 2)]


def test_unknown_frames_inside_a_turn_do_not_split_it():
    (match,) = build_matches(timeline(MULLIGAN, MINE, UNKNOWN, UNKNOWN, MINE, THEIRS, UNKNOWN, THEIRS, WIN))

    assert [(t.player, t.number) for t in match.turns] == [("me", 1), ("opponent", 1)]


def test_a_turn_seen_in_a_single_frame_still_counts():
    """The button lags the turn banner, so a quick turn may show in one sample only."""
    (match,) = build_matches(timeline(MULLIGAN, THEIRS, THEIRS, MINE, THEIRS, THEIRS, WIN))

    assert [(t.player, t.number) for t in match.turns] == [("opponent", 1), ("me", 1), ("opponent", 2)]


def test_menus_between_matches_split_a_recording_into_matches():
    states = timeline(
        UNKNOWN, MULLIGAN, MINE, THEIRS, WIN, WIN, UNKNOWN, UNKNOWN,
        MULLIGAN, THEIRS, MINE, LOSS, UNKNOWN,
    )

    first, second = build_matches(states)

    assert (first.turn_order, first.result, first.start, first.end) == ("first", "win", 1.0, 4.0)
    assert (second.turn_order, second.result, second.start, second.end) == ("second", "loss", 8.0, 11.0)


def test_result_screens_without_turns_do_not_create_matches():
    assert build_matches(timeline(WIN, UNKNOWN, LOSS, MULLIGAN, UNKNOWN)) == []


def test_a_recording_that_starts_mid_match_gives_an_incomplete_match_without_turn_order():
    (match,) = build_matches(timeline(UNKNOWN, THEIRS, MINE, THEIRS, WIN))

    assert not match.complete
    assert match.turn_order is None
    assert match.result == "win"
    assert match.start == 1.0


def test_a_recording_that_ends_mid_match_gives_a_match_without_result():
    (match,) = build_matches(timeline(MULLIGAN, MINE, THEIRS, UNKNOWN))

    assert match.result is None
    assert match.end == 2.0


def test_a_mulligan_long_after_the_last_turn_closes_a_match_whose_result_was_not_seen():
    states = timeline(MULLIGAN, MINE, THEIRS) + timeline(MULLIGAN, THEIRS, WIN, start=100.0)

    first, second = build_matches(states, idle_gap=45.0)

    assert first.result is None
    assert first.end == 2.0
    assert (second.turn_order, second.result, second.start) == ("second", "win", 100.0)


def test_a_mulligan_screen_right_after_a_turn_is_ignored():
    """An in-match dialog could look like the mulligan button; it must not split the match."""
    (match,) = build_matches(timeline(MULLIGAN, MINE, MULLIGAN, MINE, THEIRS, WIN), idle_gap=45.0)

    assert [(t.player, t.number) for t in match.turns] == [("me", 1), ("opponent", 1)]


def test_turns_long_after_the_last_turn_start_a_new_incomplete_match():
    """Both the result and the next mulligan were missed: never merge two matches."""
    states = timeline(MULLIGAN, MINE, THEIRS) + timeline(THEIRS, MINE, WIN, start=100.0)

    first, second = build_matches(states, idle_gap=45.0)

    assert (first.result, first.end) == (None, 2.0)
    assert (second.complete, second.start, second.result) == (False, 100.0, "win")
