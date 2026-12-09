"""Turn the cards seen on screen over time into card plays, each in its turn.

When a card is played the game shows it enlarged for about a second. It is seen in
several consecutive samples, sometimes with unreadable frames in between (it flips
in 3D as it appears), so sightings of the same card close in time are one play."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Literal

from ranktracker.matches import Player
from ranktracker.vision.cards import MatchedCard
from ranktracker.vision.timeline import DetectedMatch

SAME_PLAY_WINDOW = 1.0
"""Seconds since the last sighting of a card within which it is still the same play.
Playing the same card again takes longer than that."""


@dataclass(frozen=True)
class DetectedPlay:
    player: Player
    turn_number: int
    card_id: int
    name: str
    second: float
    kind: Literal["card_play", "card_added"] = "card_play"
    """card_added: the card reached my hand by an effect (in this turn, whoever's it was)."""


def attach_plays(
    matches: Sequence[DetectedMatch],
    sightings: Iterable[tuple[float, MatchedCard | None]],
    added: Iterable[tuple[float, MatchedCard | None]] = (),
) -> list[DetectedMatch]:
    """Return the matches with their plays and the cards added to my hand, in time
    order. Sightings must be in time order. A card seen on its way to my hand within a
    second of being seen played is a play still zooming in, not an addition."""
    sightings = list(sightings)
    plays = [(second, card, "card_play") for second, card in _collapse(sightings)]
    played = [(second, card) for second, card in sightings if card is not None]
    additions = [
        (second, card, "card_added")
        for second, card in _collapse(
            (second, card)
            for second, card in added
            if card is None
            or not any(
                seen.card_id == card.card_id and abs(seen_second - second) <= SAME_PLAY_WINDOW
                for seen_second, seen in played
            )
        )
    ]
    events = sorted(plays + additions, key=lambda event: event[0])
    return [replace(match, plays=_plays_in(match, events)) for match in matches]


def _collapse(sightings: Iterable[tuple[float, MatchedCard | None]]) -> list[tuple[float, MatchedCard]]:
    plays: list[tuple[float, MatchedCard]] = []
    last_seen: tuple[float, MatchedCard] | None = None
    for second, card in sightings:
        if card is None:
            continue
        same_play = (
            last_seen is not None
            and last_seen[1].card_id == card.card_id
            and second - last_seen[0] <= SAME_PLAY_WINDOW
        )
        if not same_play:
            plays.append((second, card))
        last_seen = (second, card)
    return plays


def _plays_in(match: DetectedMatch, events: Sequence[tuple[float, MatchedCard, str]]) -> list[DetectedPlay]:
    detected = []
    for second, card, kind in events:
        if not match.start <= second <= match.end:
            continue
        turn = next((turn for turn in reversed(match.turns) if turn.start <= second), None)
        if turn is None:
            continue
        detected.append(
            DetectedPlay(
                player=turn.player,
                turn_number=turn.number,
                card_id=card.card_id,
                name=card.name,
                second=second,
                kind=kind,
            )
        )
    return detected
