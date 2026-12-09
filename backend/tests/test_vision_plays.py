"""Seam: cards seen on screen over time -> card plays, each in the turn it happened.

Pure logic, driven by synthetic sightings."""

from ranktracker.vision.cards import MatchedCard
from ranktracker.vision.plays import DetectedPlay, attach_plays
from ranktracker.vision.timeline import DetectedMatch, DetectedTurn

PREMONITION = MatchedCard(card_id=10031310, name="Premonición", score=100.0)
APOLLO = MatchedCard(card_id=10102110, name="Apolo, Emisario del Cielo", score=96.0)


def match(*turns: DetectedTurn, start: float = 0.0, end: float = 100.0) -> DetectedMatch:
    return DetectedMatch(
        start=start, end=end, complete=True, turn_order="first", result="win", turns=list(turns)
    )


MY_T1 = DetectedTurn(player="me", number=1, start=10.0)
THEIR_T1 = DetectedTurn(player="opponent", number=1, start=20.0)
MY_T2 = DetectedTurn(player="me", number=2, start=30.0)


def test_consecutive_sightings_of_a_card_are_one_play_in_the_current_turn():
    sightings = [(11.0, None), (11.25, APOLLO), (11.5, APOLLO), (11.75, APOLLO), (12.0, None)]

    (result,) = attach_plays([match(MY_T1, THEIR_T1)], sightings)

    assert result.plays == [
        DetectedPlay(player="me", turn_number=1, card_id=APOLLO.card_id, name=APOLLO.name, second=11.25)
    ]


def test_a_card_unreadable_for_a_moment_is_still_one_play():
    """The card flips in 3D when it appears; some frames in the middle are unreadable."""
    sightings = [(21.0, PREMONITION), (21.25, None), (21.5, PREMONITION), (21.75, None), (22.0, PREMONITION)]

    (result,) = attach_plays([match(MY_T1, THEIR_T1)], sightings)

    assert [(p.player, p.turn_number, p.name) for p in result.plays] == [("opponent", 1, "Premonición")]


def test_the_same_card_played_again_later_counts_twice():
    sightings = [(31.0, APOLLO), (31.25, APOLLO), (31.5, None), (33.0, None), (34.0, APOLLO)]

    (result,) = attach_plays([match(MY_T1, THEIR_T1, MY_T2)], sightings)

    assert [(p.name, p.second) for p in result.plays] == [(APOLLO.name, 31.0), (APOLLO.name, 34.0)]


def test_different_cards_in_a_row_are_different_plays():
    sightings = [(12.0, APOLLO), (12.25, PREMONITION)]

    (result,) = attach_plays([match(MY_T1, THEIR_T1)], sightings)

    assert [p.name for p in result.plays] == [APOLLO.name, PREMONITION.name]


def test_plays_go_to_the_turn_in_progress():
    sightings = [(15.0, APOLLO), (25.0, PREMONITION), (35.0, APOLLO)]

    (result,) = attach_plays([match(MY_T1, THEIR_T1, MY_T2)], sightings)

    assert [(p.player, p.turn_number) for p in result.plays] == [("me", 1), ("opponent", 1), ("me", 2)]


def test_cards_seen_before_the_first_turn_or_outside_matches_are_not_plays():
    """The mulligan shows card names too; so do menus between matches."""
    sightings = [(5.0, APOLLO), (15.0, PREMONITION), (150.0, APOLLO)]

    (result,) = attach_plays([match(MY_T1, THEIR_T1, end=100.0)], sightings)

    assert [p.name for p in result.plays] == [PREMONITION.name]


def test_each_match_gets_its_own_plays():
    first = match(MY_T1, start=0.0, end=50.0)
    second = match(DetectedTurn(player="opponent", number=1, start=210.0), start=200.0, end=300.0)

    results = attach_plays([first, second], [(15.0, APOLLO), (215.0, PREMONITION)])

    assert [[p.name for p in m.plays] for m in results] == [[APOLLO.name], [PREMONITION.name]]


NONIA = MatchedCard(card_id=90023110, name="Nonia, Sirvienta Sigilosa", score=100.0)


def test_a_card_seen_on_its_way_to_my_hand_is_added_in_the_turn_it_happened():
    """Even in the opponent's turn (a Last Words of mine): it still reached my hand."""
    (result,) = attach_plays([match(MY_T1, THEIR_T1)], [], added=[(21.0, NONIA), (21.25, NONIA), (21.5, NONIA)])

    assert result.plays == [
        DetectedPlay(
            player="opponent", turn_number=1, card_id=NONIA.card_id, name=NONIA.name, second=21.0, kind="card_added"
        )
    ]


def test_a_card_seen_added_and_then_played_within_a_second_is_only_a_play():
    """A played card zooming in can look like one on its way to the hand for a frame."""
    (result,) = attach_plays([match(MY_T1, THEIR_T1)], [(11.5, APOLLO), (11.75, APOLLO)], added=[(11.25, APOLLO)])

    assert [(play.kind, play.second) for play in result.plays] == [("card_play", 11.5)]


def test_a_card_added_and_played_later_is_both():
    (result,) = attach_plays([match(MY_T1, THEIR_T1, MY_T2)], [(31.0, NONIA)], added=[(12.0, NONIA)])

    assert [(play.kind, play.turn_number) for play in result.plays] == [("card_added", 1), ("card_play", 2)]
