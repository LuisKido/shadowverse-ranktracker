"""The mulligan being chosen right now, as `live` reports it (ticket 10 of phase 2).

It lives in memory, not in the database: it only matters while the player chooses.
Starting a match ends it, and it expires on its own if nobody does."""

import time
from collections.abc import Callable
from dataclasses import dataclass, fields
from typing import Literal

from ranktracker.stats import NOTABLE_DIFFERENCE, NOTABLE_MIN_MATCHES, MulliganCardStats

LIVE_MULLIGAN_SECONDS = 120.0
"""A mulligan reported this long ago is over, even if no match was started."""

Suggestion = Literal["keep", "return", "lean_keep", "lean_return", "no_difference", "few_data"]
Leaning = Literal["above", "below", "lean_above", "lean_below", "even", "few_data"]
Habit = Literal["keeps", "returns", "mixed", "few"]
Warning = Literal["against_habit", "never_tried"]

LEAN_MIN_MATCHES = 3
"""Fewer matches than this make no leaning (ticket 31 of phase 2): with a deck winrate of
55 % or more, the adjusted winrate of a single loss is already 5 points under it."""

HABIT_MIN_DEALT = 3
"""Fewer opening hands with the card than this say nothing about what I usually do."""
HABIT_KEEP = 0.8
"""Kept at least this often: I usually keep it."""
HABIT_RETURN = 0.2
"""Kept at most this often: I usually return it."""


class LiveMulligan:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._current: tuple[int, list[int]] | None = None
        self._since = 0.0

    def set(self, deck_list_id: int, card_ids: list[int]) -> None:
        self._current = (deck_list_id, list(card_ids))
        self._since = self._clock()

    def clear(self) -> None:
        self._current = None

    def current(self) -> tuple[int, list[int]] | None:
        """(deck list, the cards dealt), or None when there is no mulligan going on."""
        if self._current is not None and self._clock() - self._since > LIVE_MULLIGAN_SECONDS:
            self._current = None
        return self._current


def leaning(n: int, adjusted: float | None, deck: float | None, notable: bool, vs_deck: str | None) -> Leaning:
    """How a card's winrate (over n matches) compares with its deck's, for a coach to
    say what to do: firm on a notable difference; with fewer matches it only leans, when
    the adjusted winrate (pulled toward the deck's) still differs by the notable margin,
    over LEAN_MIN_MATCHES matches or more."""
    if n < LEAN_MIN_MATCHES:
        return "few_data"
    if n < NOTABLE_MIN_MATCHES:
        if adjusted is None or deck is None:
            return "few_data"
        if adjusted - deck >= NOTABLE_DIFFERENCE - 1e-9:
            return "lean_above"
        if adjusted - deck <= -NOTABLE_DIFFERENCE + 1e-9:
            return "lean_below"
        return "few_data"
    if notable and vs_deck in ("above", "below"):
        return vs_deck
    return "even"


_MULLIGAN: dict[Leaning, Suggestion] = {
    "above": "keep",
    "below": "return",
    "lean_above": "lean_keep",
    "lean_below": "lean_return",
    "even": "no_difference",
    "few_data": "few_data",
}


def suggestion(card: MulliganCardStats) -> Suggestion:
    """Keep or return, with the card in hand after the mulligan."""
    return _MULLIGAN[leaning(card.in_hand.n, card.adjusted, card.deck.winrate, card.notable, card.vs_deck)]


def habit(dealt: int, kept: int) -> Habit:
    """What I usually do with the card when it is dealt (ticket 29 of phase 2)."""
    if dealt < HABIT_MIN_DEALT:
        return "few"
    rate = kept / dealt
    if rate >= HABIT_KEEP - 1e-9:
        return "keeps"
    if rate <= HABIT_RETURN + 1e-9:
        return "returns"
    return "mixed"


def warning(usual: Habit, suggested: Suggestion, kept: int, dealt: int) -> Warning | None:
    """What the player should notice before following their habit: the numbers suggest
    the opposite, or the other choice was never tried, so the numbers cannot compare them."""
    if (usual == "keeps" and suggested in ("return", "lean_return")) or (usual == "returns" and suggested in ("keep", "lean_keep")):
        return "against_habit"
    if (usual == "keeps" and kept == dealt) or (usual == "returns" and kept == 0):
        return "never_tried"
    return None


@dataclass(frozen=True)
class SideAdvice(MulliganCardStats):
    """A card's mulligan statistics going first or second, with what they suggest and
    what I usually do with it."""

    suggestion: Suggestion = "few_data"
    habit: Habit = "few"
    warning: Warning | None = None

    @classmethod
    def of(cls, card: MulliganCardStats) -> "SideAdvice":
        suggested = suggestion(card)
        usual = habit(card.dealt, card.kept)
        return cls(
            **{entry.name: getattr(card, entry.name) for entry in fields(card)},
            suggestion=suggested,
            habit=usual,
            warning=warning(usual, suggested, card.kept, card.dealt),
        )


@dataclass(frozen=True)
class LiveCard:
    card_id: int
    base_card_id: int
    name: str
    cost: int
    first: SideAdvice | None
    """None when the card was never in a hand going first."""
    second: SideAdvice | None


@dataclass(frozen=True)
class LiveMulliganView:
    deck_list_id: int
    deck_id: int
    deck_name: str
    cards: list[LiveCard]
    """In the order they were dealt."""
