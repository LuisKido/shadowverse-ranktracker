"""Seam: the screen-state timeline of a recording -> the matches it contains.

Pure logic, driven by synthetic sequences of (second, screen state)."""

from ranktracker.vision.screen import ScreenState
from ranktracker.vision.timeline import DetectedTurn, build_matches

MULLIGAN = ScreenState.MULLIGAN
MINE = ScreenState.MY_TURN
THEIRS = ScreenState.OPPONENT_TURN
MY_BANNER = ScreenState.MY_TURN_START
THEIR_BANNER = ScreenState.OPPONENT_TURN_START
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


def test_a_turn_banner_starts_the_turn_even_if_the_button_still_shows_the_previous_one():
    """The button changes 2-3 s after the banner; meanwhile it still shows the old turn."""
    states = timeline(MULLIGAN, THEIRS, THEIRS, MY_BANNER, THEIRS, THEIRS, MINE, MINE, WIN, step=1.0)

    (match,) = build_matches(states)

    assert match.turns == [
        DetectedTurn(player="opponent", number=1, start=1.0),
        DetectedTurn(player="me", number=1, start=3.0),
    ]


def test_a_button_that_lags_the_banner_by_more_than_4_s_does_not_create_turns():
    """Match #34: late in the match the start-of-turn effects held the button on the
    opponent's turn for 5 s after "TU TURNO"; that gave a 1 s opponent turn and a new
    turn of mine that never happened."""
    states = timeline(MULLIGAN, THEIRS, THEIRS, MY_BANNER, THEIRS, THEIRS, THEIRS, THEIRS, THEIRS, THEIRS, MINE, MINE, WIN)

    (match,) = build_matches(states)

    assert match.turns == [
        DetectedTurn(player="opponent", number=1, start=1.0),
        DetectedTurn(player="me", number=1, start=3.0),
    ]


def test_once_the_button_agrees_with_the_banner_it_changes_turns_again():
    """A quick turn with a missed banner: the button alone ends it, right after agreeing."""
    states = timeline(MULLIGAN, MY_BANNER, MINE, THEIRS, THEIRS, WIN)

    (match,) = build_matches(states)

    assert [(t.player, t.start) for t in match.turns] == [("me", 1.0), ("opponent", 3.0)]


def test_a_misread_banner_stops_silencing_the_button_after_a_while():
    """A banner read wrongly is never confirmed by the button; it cannot freeze the turn."""
    states = timeline(MULLIGAN, MINE, MINE, THEIR_BANNER) + timeline(MINE, MINE, THEIRS, WIN, start=30.0)

    (match,) = build_matches(states)

    assert [(t.player, t.start) for t in match.turns] == [("me", 1.0), ("opponent", 3.0), ("me", 30.0), ("opponent", 32.0)]


def test_the_button_is_trusted_again_once_the_banner_lag_is_over():
    """If a banner is missed, the button alone still changes turns."""
    states = timeline(MULLIGAN, MY_BANNER, MINE, start=0.0) + timeline(THEIRS, WIN, start=20.0)

    (match,) = build_matches(states)

    assert [(t.player, t.start) for t in match.turns] == [("me", 1.0), ("opponent", 20.0)]


def test_a_banner_of_the_other_player_always_starts_a_new_turn():
    states = timeline(MULLIGAN, MY_BANNER, THEIR_BANNER, THEIRS, WIN, step=0.5)

    (match,) = build_matches(states)

    assert [(t.player, t.start) for t in match.turns] == [("me", 0.5), ("opponent", 1.0)]


def test_a_banner_during_its_own_turn_does_not_split_it():
    (match,) = build_matches(timeline(MULLIGAN, MY_BANNER, MINE, MY_BANNER, MINE, THEIR_BANNER, WIN))

    assert [(t.player, t.number) for t in match.turns] == [("me", 1), ("opponent", 1)]
