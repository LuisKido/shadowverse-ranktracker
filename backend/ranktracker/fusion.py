"""Is a card with Fusion that live saw enlarged a play, or its Fusion? (ticket 15 of phase 2)

The game shows a card with Fusion enlarged when the Fusion is used, without playing it,
and the detector reads that as a play. A follower that was played enters the field, so a
play live saw waits a few seconds for the field live reads: the follower showing up on
that player's side makes it a play, and its absence a Fusion. An amulet or a spell, or a
play with no recent field, cannot be told yet: it stays doubtful. The decision is stored
on the event, since the field lives only in memory."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from ranktracker.card_effects import has_fusion
from ranktracker.latam import Card

if TYPE_CHECKING:  # live_board imports matches, which imports this module
    from ranktracker.live_board import BoardField

FusionState = Literal["pending", "fusion", "unconfirmed"]
"""pending: waiting for the field; fusion: not a play; unconfirmed: could not be told.
None on an event: a play like any other."""

FUSION_WINDOW_SECONDS = 8.0
"""How long a play waits for its follower on the field: live publishes the field when it
settles (~1 s), names arrive within a second or two, and it republishes every 5 s."""
STALE_FIELD_SECONDS = 15.0
"""A field older than this when the card is seen says nothing about the play: live is
not reading it."""
MAX_FOLLOWERS = 5
"""A side holds at most this many cards: a follower cannot be played on a full side."""
FOLLOWER = 1


def fusion_doubt(name: str, state: FusionState | None) -> str | None:
    """Why the play does not count, for the player, or None."""
    if state == "pending":
        return f"{name} tiene Fusión: espero unos segundos a ver si entra al campo para saber si se jugó."
    if state == "fusion":
        return (
            f"{name} no entró al campo: se usó su Fusión, que no es una jugada, y no cuenta. "
            "Si se jugó, quítala con ✕ y agrégala en Corregir."
        )
    if state == "unconfirmed":
        return f"{name} tiene Fusión y no se pudo ver si se jugó o se usó la Fusión: no cuenta."
    return None


@dataclass(frozen=True)
class _Pending:
    side: str
    name: str
    already: int
    """Followers with that name on that side when the card was seen."""
    since: float


class FusionCheck:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._pending: dict[int, _Pending] = {}

    def judge(self, card: Card, player: str, field: BoardField | None) -> FusionState | None:
        """The state of a play of `card` that live saw now; None when it has no Fusion."""
        if not has_fusion(card):
            return None
        if card.type != FOLLOWER or field is None or field.age_seconds > STALE_FIELD_SECONDS:
            return "unconfirmed"
        if len(_side(field, player)) >= MAX_FOLLOWERS:
            return "fusion"
        return "pending"

    def wait(self, event_id: int, card: Card, player: str, field: BoardField) -> None:
        """Follow a pending play until its follower shows up or the window closes."""
        already = sum(1 for follower in _side(field, player) if follower.name == card.name)
        self._pending[event_id] = _Pending(side=player, name=card.name, already=already, since=self._clock())

    def resolve(self, field: BoardField | None) -> dict[int, FusionState | None]:
        """The pending plays decided by now, by event id."""
        now = self._clock()
        decided: dict[int, FusionState | None] = {}
        for event_id, pending in list(self._pending.items()):
            on_field = 0 if field is None else sum(1 for follower in _side(field, pending.side) if follower.name == pending.name)
            if on_field > pending.already:
                decided[event_id] = None
            elif now - pending.since >= FUSION_WINDOW_SECONDS:
                read_since = field is not None and now - field.age_seconds > pending.since
                decided[event_id] = "fusion" if read_since else "unconfirmed"
            else:
                continue
            del self._pending[event_id]
        return decided

    def clear(self) -> None:
        self._pending.clear()


def _side(field: BoardField, player: str):
    return field.me if player == "me" else field.opponent
