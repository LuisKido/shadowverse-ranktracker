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
one left where one died. It keeps its name until the new look finds one.

Between two settled readings of a turn, the attacks and the followers destroyed are
deduced (ranktracker.vision.combat, ticket 28). Each is handed on once its followers
have names; a destroyed one, once it has not come back for a few seconds. A board left
empty all at once is an animation covering it, not every follower dying, unless it stays
empty. A reading with numbers it could not read is not compared. The result of the last
attacks of a turn often settles once the next turn has begun: the first comparison of a
turn is still the previous one's. Followers keep their order on the field, so one that
moved aside (an amulet took a place) and shows the same numbers is the same one."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from ranktracker.vision.combat import Board, Combat, Unit, deduce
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


@dataclass(frozen=True)
class Named:
    """What identify found: the card, and how to show it."""

    card_id: int
    name: str


@dataclass(frozen=True)
class CombatEvent:
    kind: str
    """"attack" (card_id attacked other_card_id, or the leader); "destroyed" /
    "opponent_destroyed" (my / the opponent's card_id was destroyed, by other_card_id)."""
    card_id: int
    name: str
    other_card_id: int | None = None
    other_name: str | None = None
    at_leader: bool = False
    player: str | None = None
    """Whose turn it happened in: "me" or "opponent"."""


@dataclass(eq=False)
class _Slot:
    x: int
    attack: int | None
    defense: int | None
    name: str | None = None
    card_id: int | None = None
    tries: int = 0
    tried_at: float = float("-inf")
    asking: bool = False
    """A name is being looked for in the background."""
    confirmed: bool = False
    """Its name was found with the numbers it shows now."""


@dataclass
class _Waiting:
    """A deduced event waiting for its followers' names (or, for a destroyed one, to be
    sure it does not come back)."""

    kind: str
    side: str
    slot: _Slot
    other: _Slot | None
    since: float
    at_leader: bool = False
    turn_side: str | None = None


class FieldWatcher:
    def __init__(
        self,
        read: Callable[[np.ndarray], Field],
        write: Callable[[str], None],
        identify: Callable[[np.ndarray, str, FieldFollower], Named | str | None] | None = None,
        submit: Callable[[Callable[[], None]], object] | None = None,
        publish: Callable[[dict], None] | None = None,
        combat: Callable[[CombatEvent], None] | None = None,
    ) -> None:
        """identify: which card a follower on a frame is (a bare name has no card, so it
        takes no part in combat events), or None; submit: runs a job (identify can take
        a second), by default right away; publish: gets each field shown, and again when
        a name arrives, as the app's live field takes it; combat: gets each attack and
        destroyed follower."""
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
        self._combat = combat
        self._turn: ScreenState | None = None
        self._baseline: Board | None = None
        self._baseline_side: str | None = None  # whose turn the baseline was read in
        self._covered_since: float | None = None  # the board went empty all at once then
        self._waiting: list[_Waiting] = []

    def observe(self, second: float, frame: np.ndarray, state: ScreenState) -> None:
        if self._named_since_published and self._shown is not None:
            # A name arrived in the background: publish here, on the frames' thread.
            self._named_since_published = False
            self._send(second)
        if state not in TURN_STATES:
            self._pending, self._pending_count = None, 0
            return
        if state != self._turn:
            if self._turn is not None:
                self._hand_on(second, turn_over=True)
            self._turn = state
            self._pending = None  # read the board again: from then on, it is the new turn's
        field = self._read(frame)
        key = _key(field)
        if key == self._pending:
            self._pending_count += 1
        else:
            self._pending, self._pending_count = key, 1
        needed = VANISH_STABLE_READS if self._vanishing(field) else STABLE_READS
        if self._pending_count == needed:
            self._settle(second, frame, field)
            self._fight(second, state)
        elif self._pending_count > needed:
            self._retry(second, frame)
            if self._covered_since is not None and second - self._covered_since >= GONE_SECONDS:
                self._fight(second, state, still_empty=True)
        self._hand_on(second)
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

    def _fight(self, second: float, state: ScreenState, still_empty: bool = False) -> None:
        """Deduce what happened since the last settled reading compared."""
        now = self._board()
        if _unreadable(now):
            return  # compare what comes next with the last reading that could be read
        emptied = not (now.opponent or now.me) and self._baseline is not None and (self._baseline.opponent or self._baseline.me)
        if emptied and not still_empty:
            # All gone at once: an animation covers the board; compare with what comes back,
            # or with the empty board if it stays so.
            if self._covered_since is None:
                self._covered_since = second
            return
        self._covered_since = None
        side_now = "me" if state == ScreenState.MY_TURN else "opponent"
        before, turn_side = self._baseline, self._baseline_side
        self._baseline, self._baseline_side = now, side_now
        if before is None or self._combat is None:
            return
        combat = deduce(before, now, turn_side)
        if not combat.clear:
            self._write("[campo] Cambios que no explica un único Ataque: no registro Ataques")
        self._wait_for(second, turn_side, combat)

    def _wait_for(self, second: float, turn_side: str, combat: Combat) -> None:
        side_of = {slot: side for side in SIDES for slot in self._slots[side]}
        side_of.update({slot: side for side in SIDES for _, slot in self._gone[side]})
        for attack in combat.attacks:
            self._waiting.append(
                _Waiting("attack", turn_side, attack.attacker, attack.target, second, attack.target is None, turn_side)
            )
        for destroyed in combat.destroyed:
            side = side_of.get(destroyed.key, turn_side)
            kind = "destroyed" if side == "me" else "opponent_destroyed"
            self._waiting.append(_Waiting(kind, side, destroyed.key, destroyed.by, second, turn_side=turn_side))

    def _hand_on(self, second: float, turn_over: bool = False) -> None:
        """Hands on the deduced events that are ready; at the end of the turn, all of them."""
        if not self._waiting:
            return
        on_field = {slot for side in SIDES for slot in self._slots[side]}
        waiting = []
        for event in self._waiting:
            if event.kind != "attack" and event.slot in on_field:
                continue  # it came back: it was not destroyed
            settled = event.kind == "attack" or turn_over or second - event.since >= GONE_SECONDS
            named = event.slot.card_id is not None and (event.other is None or event.other.card_id is not None)
            if settled and named:
                self._emit(event)
            elif turn_over and event.slot.card_id is not None and event.kind != "attack":
                self._emit(_Waiting(event.kind, event.side, event.slot, None, event.since, turn_side=event.turn_side))  # its cause has no name
            elif turn_over:
                self._write(f"[campo] Sin nombre, no lo registro: {_describe(event)}")
            else:
                waiting.append(event)
        self._waiting = waiting

    def _emit(self, event: _Waiting) -> None:
        other = event.other
        self._combat(
            CombatEvent(
                event.kind,
                event.slot.card_id,
                event.slot.name,
                other_card_id=other.card_id if other else None,
                other_name=other.name if other else None,
                at_leader=event.at_leader,
                player=event.turn_side,
            )
        )
        self._write(f"[campo] {_describe(event)}")

    def _board(self) -> Board:
        units = lambda side: tuple(Unit(slot, slot.attack, slot.defense, slot.card_id) for slot in self._slots[side])
        return Board(units("opponent"), units("me"), self._leaders["opponent"], self._leaders["me"])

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
        matched = {j: old[i] for i, j in _align(old, followers)}
        taken_old = {i for i, slot in enumerate(old) if any(slot is kept for kept in matched.values())}
        gone = [(left, slot) for left, slot in self._gone[side] if second - left <= GONE_SECONDS]
        gone += [(second, slot) for i, slot in enumerate(old) if i not in taken_old]
        slots, ask = [], []
        for j, follower in enumerate(followers):
            slot = matched.get(j) or self._back(gone, follower)
            if slot is None:
                slot = _Slot(follower.x, follower.attack, follower.defense)
                ask.append(slot)
            elif (slot.attack, slot.defense) != (follower.attack, follower.defense) or abs(slot.x - follower.x) > SAME_FOLLOWER_X:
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
        """The follower that left a moment ago and this one is, if any: near, with the same
        attack and no more defense (it may have been damaged while the board was covered)."""
        near = [
            (abs(slot.x - follower.x) + OTHER_DEFENSE_COST * (slot.defense != follower.defense), index)
            for index, (_, slot) in enumerate(gone)
            if slot.attack == follower.attack
            and slot.defense is not None
            and follower.defense is not None
            and follower.defense <= slot.defense
            and abs(slot.x - follower.x) <= SAME_FOLLOWER_X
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
                found = identify(still, side, follower)
                if found is None or (slot.attack, slot.defense) != (follower.attack, follower.defense):
                    return  # not found, or its numbers changed meanwhile: it will be looked at again
                name, card_id = (found, None) if isinstance(found, str) else (found.name, found.card_id)
                slot.confirmed, slot.card_id = True, card_id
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


def _align(old: list[_Slot], followers: list[FieldFollower]) -> list[tuple[int, int]]:
    """Which old slot each follower is, keeping their order on the field: as many as can
    be, then the closest. A pair is the same follower when it is near, or when it shows
    the same numbers (it moved aside)."""
    allowed = lambda slot, follower: abs(slot.x - follower.x) <= SAME_FOLLOWER_X or (
        None not in (slot.attack, slot.defense) and (slot.attack, slot.defense) == (follower.attack, follower.defense)
    )
    # best[i][j]: (matches, -cost, pairs) aligning old[i:] with followers[j:]
    best = [[(0, 0.0, ())] * (len(followers) + 1) for _ in range(len(old) + 1)]
    for i in range(len(old) - 1, -1, -1):
        for j in range(len(followers) - 1, -1, -1):
            options = [best[i + 1][j], best[i][j + 1]]
            if allowed(old[i], followers[j]):
                matches, cost, pairs = best[i + 1][j + 1]
                options.append((matches + 1, cost - _cost(old[i], followers[j]), ((i, j), *pairs)))
            best[i][j] = max(options, key=lambda option: option[:2])
    return list(best[0][0][2])


def _unreadable(board: Board) -> bool:
    return (
        board.opponent_leader is None
        or board.my_leader is None
        or any(None in (unit.attack, unit.defense) for unit in (*board.opponent, *board.me))
    )


def _describe(event: _Waiting) -> str:
    name = lambda slot: slot.name or "?"
    if event.kind == "attack":
        return f"Ataque: {name(event.slot)} → {'líder' if event.at_leader else name(event.other)}"
    return f"Destruido: {name(event.slot)}" + (f" (por {name(event.other)})" if event.other else "")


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
