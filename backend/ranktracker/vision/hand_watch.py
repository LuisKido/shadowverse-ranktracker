"""Follow my hand during a match and hand it to the app (ticket 14 of phase 2).

Reading my hand means comparing art, so it is read every READ_EVERY seconds, in the
background when given a way to run it there, not on every frame. A reading is handed on
once the next one agrees with it (the mouse over a card, a card being dragged or drawn
make it change) and it differs from the last one handed on; an unchanged hand, again now
and then, so the app can tell a quiet hand from live having stopped."""

from collections.abc import Callable

import numpy as np

from ranktracker.vision.hand import Hand
from ranktracker.vision.screen import ScreenState

READ_EVERY = 0.5
"""Seconds between readings: a hand that holds still is handed on in ~1 s."""
REPUBLISH_SECONDS = 5.0
TURN_STATES = (ScreenState.MY_TURN, ScreenState.OPPONENT_TURN)

_Key = tuple


class HandWatcher:
    def __init__(
        self,
        read: Callable[[np.ndarray], Hand],
        publish: Callable[[dict], None],
        write: Callable[[str], None],
        name_of: Callable[[int], str | None],
        submit: Callable[[Callable[[], None]], object] | None = None,
    ) -> None:
        """read: my hand on a frame; publish: gets each hand handed on, as the app's live
        hand takes it; write: a line for the console when the hand changes; submit: runs
        a reading (it can take a fraction of a second), by default right away."""
        self._read = read
        self._publish = publish
        self._write = write
        self._name_of = name_of
        self._submit = submit or (lambda job: job())
        self._read_at = float("-inf")
        self._reading = False
        self._ready: list[tuple[float, Hand, ScreenState]] = []
        self._previous: _Key | None = None
        self._published: _Key | None = None
        self._published_at = float("-inf")

    def observe(self, second: float, frame: np.ndarray, state: ScreenState) -> None:
        self._hand_on()
        if state not in TURN_STATES or self._reading or second - self._read_at < READ_EVERY:
            return
        self._read_at, self._reading = second, True

        def job() -> None:
            try:
                self._ready.append((second, self._read(frame), state))
            finally:
                self._reading = False

        self._submit(job)
        self._hand_on()

    def _hand_on(self) -> None:
        while self._ready:
            second, hand, state = self._ready.pop(0)
            self._consider(second, hand, state)

    def _consider(self, second: float, hand: Hand, state: ScreenState) -> None:
        if hand.count is not None and len(hand.cards) > hand.count:
            self._previous = None  # a card on its way in or out: not the hand yet
            return
        key = (hand.count, tuple((card.cost, card.card_id, card.doubtful) for card in hand.cards))
        stable, self._previous = key == self._previous, key
        if not stable:
            return
        changed = key != self._published
        if not changed and second - self._published_at < REPUBLISH_SECONDS:
            return
        self._published, self._published_at = key, second
        if changed:
            self._write(f"[mano {_clock(second)}] {self._describe(hand)}")
        self._publish(
            {
                "count": hand.count,
                "my_turn": state == ScreenState.MY_TURN,
                "cards": [{"card_id": card.card_id, "cost": card.cost, "doubtful": card.doubtful} for card in hand.cards],
            }
        )

    def _describe(self, hand: Hand) -> str:
        shown = []
        for card in hand.cards:
            name = (self._name_of(card.card_id) if card.card_id is not None else None) or "sin leer"
            shown.append(f"{'?' if card.cost is None else card.cost} {name}{' (?)' if card.doubtful else ''}")
        missing = (hand.count or 0) - len(hand.cards)
        if missing > 0:
            shown.append(f"+{missing} sin ver")
        return " · ".join(shown) or "vacía"


def _clock(second: float) -> str:
    minutes, seconds = divmod(int(second), 60)
    return f"{minutes:02d}:{seconds:02d}"
