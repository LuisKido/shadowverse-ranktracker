"""Show the field as it changes during a match, to try the field reader live (ticket 09
of phase 2): each follower with its name, attack and defense, and each leader's defense.

A reading is shown once it holds still for a few frames (animations make it flicker)
and differs from the last one shown. Followers are followed from one reading to the
next by where they are and what they show, since the row re-centres when one arrives
or leaves, and each new one is named by its art, without holding up the frames.

Animations (a card shown big, a super evolution, an attack) cover the board for a
moment, so a reading where followers are missing has to hold longer before they count
as gone; and one that comes back soon where it was, with the same numbers, keeps its
name. A follower that could not be named (an effect covered it) is looked for again
every few seconds (ticket 27 of phase 2).

A follower whose numbers change is looked at again: it may have evolved, or be another
one left where one died. It keeps its name until the new look finds one."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from ranktracker.vision.field import Field, FieldFollower
from ranktracker.vision.screen import ScreenState

STABLE_READS = 3
"""Identical readings in a row before the field counts as settled (~0.75 s at 4 fps)."""
VANISH_STABLE_READS = 6
"""The same, when followers shown are missing from the reading (~1.5 s): animations
cover the board for about a second."""
GONE_SECONDS = 5.0
"""How long a follower that left is remembered: if one with its numbers comes back near
where it was, it is the same one, and keeps its name."""
NAME_RETRY_SECONDS = 2.0
MAX_NAME_TRIES = 5
"""An unnamed follower is looked for again this often, this many times in all."""
SAME_FOLLOWER_X = 130
"""How far a follower can move between two settled readings: half the ~224 px between
followers when the row re-centres, plus some slack."""
OTHER_ATTACK_COST = 50
OTHER_DEFENSE_COST = 20
"""Cost (in px) of pairing followers whose numbers differ: defense changes with damage
more often than attack does."""
REPUBLISH_SECONDS = 5.0
"""An unchanged field is published again this often during a turn, so the app can tell
a quiet field from live having stopped."""
TURN_STATES = (ScreenState.MY_TURN, ScreenState.OPPONENT_TURN)
SIDES = {"opponent": "Rival", "me": "Tú"}


@dataclass(eq=False)
class _Slot:
    x: int
    attack: int | None
    defense: int | None
    name: str | None = None
    tries: int = 0
    tried_at: float = float("-inf")
    asking: bool = False
    """A name is being looked for in the background."""
    confirmed: bool = False
    """Its name was found with the numbers it shows now."""


class FieldWatcher:
    def __init__(
        self,
        read: Callable[[np.ndarray], Field],
        write: Callable[[str], None],
        identify: Callable[[np.ndarray, str, FieldFollower], str | None] | None = None,
        submit: Callable[[Callable[[], None]], object] | None = None,
        publish: Callable[[dict], None] | None = None,
    ) -> None:
        """identify: the name of a follower on a frame, or None; submit: runs a job
        (identify can take a second), by default right away; publish: gets each field
        shown, and again when a name arrives, as the app's live field takes it."""
        self._read = read
        self._publish = publish
        self._named_since_published = False
        self._published_at: float | None = None
        self._write = write
        self._identify = identify
        self._submit = submit or (lambda job: job())
        self._pending: tuple | None = None
        self._pending_count = 0
        self._slots: dict[str, list[_Slot]] = {side: [] for side in SIDES}
        self._gone: dict[str, list[tuple[float, _Slot]]] = {side: [] for side in SIDES}
        self._leaders: dict[str, int | None] = {side: None for side in SIDES}
        self._shown: tuple | None = None

    def observe(self, second: float, frame: np.ndarray, state: ScreenState) -> None:
        if self._named_since_published and self._shown is not None:
            # A name arrived in the background: publish here, on the frames' thread.
            self._named_since_published = False
            self._send(second)
        if state not in TURN_STATES:
            self._pending, self._pending_count = None, 0
            return
        field = self._read(frame)
        key = _key(field)
        if key == self._pending:
            self._pending_count += 1
        else:
            self._pending, self._pending_count = key, 1
        needed = VANISH_STABLE_READS if self._vanishing(field) else STABLE_READS
        if self._pending_count == needed:
            self._settle(second, frame, field)
        elif self._pending_count > needed:
            self._retry(second, frame)
        if self._shown is not None and self._published_at is not None and second - self._published_at >= REPUBLISH_SECONDS:
            self._send(second)

    def _vanishing(self, field: Field) -> bool:
        return len(field.opponent) < len(self._slots["opponent"]) or len(field.me) < len(self._slots["me"])

    def _retry(self, second: float, frame: np.ndarray) -> None:
        for side in SIDES:
            for slot in self._slots[side]:
                if (
                    not slot.confirmed
                    and not slot.asking
                    and slot.tries < MAX_NAME_TRIES
                    and second - slot.tried_at >= NAME_RETRY_SECONDS
                ):
                    self._name(second, frame, side, slot)

    def _settle(self, second: float, frame: np.ndarray, field: Field) -> None:
        for side, leader in (("opponent", field.opponent_leader), ("me", field.my_leader)):
            if leader is not None:
                self._leaders[side] = leader
        for side, followers in (("opponent", field.opponent), ("me", field.me)):
            self._slots[side] = self._follow(second, frame, side, self._slots[side], followers)
        shown = (
            tuple((slot.attack, slot.defense) for side in SIDES for slot in self._slots[side]),
            tuple(len(self._slots[side]) for side in SIDES),
            tuple(self._leaders.values()),
        )
        if shown != self._shown:
            self._shown = shown
            self._write(self._line(second))
            self._named_since_published = False
            self._send(second)

    def _send(self, second: float) -> None:
        if self._publish is None:
            return
        self._published_at = second
        follower = lambda slot: {"name": slot.name, "attack": slot.attack, "defense": slot.defense}
        self._publish(
            {
                "opponent_leader": self._leaders["opponent"],
                "my_leader": self._leaders["me"],
                "opponent": [follower(slot) for slot in self._slots["opponent"]],
                "me": [follower(slot) for slot in self._slots["me"]],
            }
        )

    def _follow(
        self, second: float, frame: np.ndarray, side: str, old: list[_Slot], followers: list[FieldFollower]
    ) -> list[_Slot]:
        pairs = sorted(
            (_cost(slot, follower), i, j)
            for i, slot in enumerate(old)
            for j, follower in enumerate(followers)
            if abs(slot.x - follower.x) <= SAME_FOLLOWER_X
        )
        taken_old, matched = set(), {}
        for _, i, j in pairs:
            if i not in taken_old and j not in matched:
                taken_old.add(i)
                matched[j] = old[i]
        gone = [(left, slot) for left, slot in self._gone[side] if second - left <= GONE_SECONDS]
        gone += [(second, slot) for i, slot in enumerate(old) if i not in taken_old]
        slots, ask = [], []
        for j, follower in enumerate(followers):
            slot = matched.get(j) or self._back(gone, follower)
            if slot is None:
                slot = _Slot(follower.x, follower.attack, follower.defense)
                ask.append(slot)
            elif (slot.attack, slot.defense) != (follower.attack, follower.defense):
                slot.confirmed, slot.tries, slot.tried_at = False, 0, float("-inf")
                ask.append(slot)
            slot.x, slot.attack, slot.defense = follower.x, follower.attack, follower.defense
            slots.append(slot)
        self._gone[side] = gone
        self._slots[side] = slots  # so a name asked for below knows its follower is there
        for slot in ask:
            if not slot.asking:
                self._name(second, frame, side, slot)
        return slots

    @staticmethod
    def _back(gone: list[tuple[float, _Slot]], follower: FieldFollower) -> _Slot | None:
        """The follower that left a moment ago and this one is, if any: same numbers, near."""
        near = [
            (abs(slot.x - follower.x), index)
            for index, (_, slot) in enumerate(gone)
            if (slot.attack, slot.defense) == (follower.attack, follower.defense) and abs(slot.x - follower.x) <= SAME_FOLLOWER_X
        ]
        if not near:
            return None
        return gone.pop(min(near)[1])[1]

    def _name(self, second: float, frame: np.ndarray, side: str, slot: _Slot) -> None:
        if self._identify is None:
            return
        identify, still = self._identify, frame.copy() if isinstance(frame, np.ndarray) else frame
        follower = FieldFollower(slot.x, slot.attack, slot.defense)
        slot.tries, slot.tried_at, slot.asking = slot.tries + 1, second, True

        def job() -> None:
            try:
                if not any(slot is shown for shown in self._slots[side]):
                    return  # it left the field while waiting: looking for it would hold up the rest
                name = identify(still, side, follower)
                if name is None or (slot.attack, slot.defense) != (follower.attack, follower.defense):
                    return  # not found, or its numbers changed meanwhile: it will be looked at again
                slot.confirmed = True
                if name != slot.name:
                    slot.name = name
                    self._named_since_published = True
                    self._write(f"[campo] {SIDES[side]}: {name}")
            finally:
                slot.asking = False

        self._submit(job)

    def _line(self, second: float) -> str:
        minutes, seconds = divmod(int(second), 60)
        parts = []
        for side, label in SIDES.items():
            slots = " · ".join(f"{slot.name or '?'} {_number(slot.attack)}/{_number(slot.defense)}" for slot in self._slots[side])
            parts.append(f"{label} (líder {_number(self._leaders[side])}): {slots or '—'}")
        return f"[campo {minutes:02d}:{seconds:02d}] " + " | ".join(parts)


def _key(field: Field) -> tuple:
    """What a reading shows, without the pixel-level jitter of where things are."""
    return (
        tuple((follower.attack, follower.defense) for follower in field.opponent),
        tuple((follower.attack, follower.defense) for follower in field.me),
        field.opponent_leader,
        field.my_leader,
    )


def _cost(slot: _Slot, follower: FieldFollower) -> float:
    return (
        abs(slot.x - follower.x)
        + OTHER_ATTACK_COST * (slot.attack != follower.attack)
        + OTHER_DEFENSE_COST * (slot.defense != follower.defense)
    )


def _number(value: int | None) -> str:
    return "?" if value is None else str(value)
