"""Deduce the attacks between two settled readings of the field in a turn, and the
followers destroyed (ticket 28 of phase 2).

Nothing on screen says who attacked whom: only the numbers change. When follower A
attacks follower B, B loses A's attack in defense and A loses B's (either dies when it
runs out); when A attacks the leader, the leader loses A's attack. Only the player whose
turn it is attacks, each follower at most once between two readings.

Every way of assigning the turn player's followers to a target (one of the other side's,
the leader, or none) is tried. A follower can also die by an effect, so among the
assignments that explain every change, those leaving the fewest deaths without an attack
win; the attacks are kept only when exactly one does, or when all that do are the same
cards doing the same (two alike followers, either of which attacked). A follower that grew (evolved, buffed) or arrived is left out of
combat; one whose numbers could not be read makes the comparison unclear. A follower
that is gone was destroyed: by the follower it fought, when the attacks explain it."""

from collections.abc import Hashable
from dataclasses import dataclass
from itertools import product

LEADER = "leader"


@dataclass(frozen=True)
class Unit:
    key: Hashable
    """Who it is from one reading to the next (the field watcher's slot)."""
    attack: int | None
    defense: int | None
    card: Hashable | None = None
    """Which card it is, when known: followers of the same card are alike."""


@dataclass(frozen=True)
class Board:
    opponent: tuple[Unit, ...]
    me: tuple[Unit, ...]
    opponent_leader: int | None
    my_leader: int | None

    def side(self, side: str) -> tuple[Unit, ...]:
        return self.me if side == "me" else self.opponent

    def leader(self, side: str) -> int | None:
        return self.my_leader if side == "me" else self.opponent_leader


@dataclass(frozen=True)
class Attack:
    attacker: Hashable
    target: Hashable | None
    """None: the leader."""


@dataclass(frozen=True)
class Destroyed:
    key: Hashable
    by: Hashable | None
    """The follower it fought, when the attacks explain its death."""


@dataclass(frozen=True)
class Combat:
    attacks: tuple[Attack, ...]
    destroyed: tuple[Destroyed, ...]
    clear: bool
    """False when no single set of attacks explains the changes: there are none here."""


def deduce(before: Board, after: Board, turn_side: str) -> Combat:
    other_side = "opponent" if turn_side == "me" else "me"
    now = {unit.key: unit for side in ("opponent", "me") for unit in after.side(side)}
    ours, theirs = before.side(turn_side), before.side(other_side)
    gone = [unit for unit in (*theirs, *ours) if unit.key not in now]

    if any(_unknown(unit) or (unit.key in now and _unknown(now[unit.key])) for unit in (*theirs, *ours)):
        return Combat((), tuple(Destroyed(unit.key, None) for unit in gone), clear=False)

    fighting = lambda unit: unit.key not in now or not _grew(unit, now[unit.key])
    ours = [unit for unit in ours if fighting(unit)]
    theirs = [unit for unit in theirs if fighting(unit)]
    leader_before, leader_after = before.leader(other_side), after.leader(other_side)
    leader_loss = None if leader_before is None or leader_after is None else leader_before - leader_after

    attackers = [unit for unit in ours if unit.attack > 0]
    choices = [None, LEADER, *(unit.key for unit in theirs)] if leader_loss is not None else [None, *(unit.key for unit in theirs)]
    explanations = [
        targets
        for targets in product(choices, repeat=len(attackers))
        if _explains(dict(zip((unit.key for unit in attackers), targets)), ours, theirs, now, leader_loss or 0)
    ]
    if explanations:
        unexplained = [_deaths_without_attack(dict(zip((unit.key for unit in attackers), targets)), gone) for targets in explanations]
        explanations = [targets for targets, count in zip(explanations, unexplained) if count == min(unexplained)]
    card_of = {unit.key: unit.key if unit.card is None else ("card", unit.card) for unit in (*ours, *theirs)}
    card_of[LEADER], card_of[None] = LEADER, None
    alike = lambda targets: sorted(
        (repr(card_of[unit.key]), repr(card_of[target])) for unit, target in zip(attackers, targets) if target is not None
    )
    if not explanations or any(alike(targets) != alike(explanations[0]) for targets in explanations):
        return Combat((), tuple(Destroyed(unit.key, None) for unit in gone), clear=False)

    chosen = {unit.key: target for unit, target in zip(attackers, explanations[0]) if target is not None}
    attacks = tuple(Attack(attacker, None if target == LEADER else target) for attacker, target in chosen.items())
    return Combat(attacks, tuple(Destroyed(unit.key, _killer(unit.key, chosen)) for unit in gone), clear=True)


def _explains(targets: dict, ours: list[Unit], theirs: list[Unit], now: dict, leader_loss: int) -> bool:
    attack_of = {unit.key: unit.attack for unit in ours}
    their_attack = {unit.key: unit.attack for unit in theirs}
    if sum(attack_of[key] for key, target in targets.items() if target == LEADER) != leader_loss:
        return False
    for unit in theirs:
        hits = [attack_of[key] for key, target in targets.items() if target == unit.key]
        if not _took(unit, now.get(unit.key), hits):
            return False
    for unit in ours:
        target = targets.get(unit.key)
        hits = [their_attack[target]] if target not in (None, LEADER) else []
        if not _took(unit, now.get(unit.key), hits):
            return False
    return True


def _took(unit: Unit, after: Unit | None, hits: list[int]) -> bool:
    """Whether these hits leave the unit as it is now (gone: dead)."""
    if after is None:
        # Dead: by these hits (the last one finished it), or by an effect when there were none.
        return not hits or (sum(hits) >= unit.defense and sum(hits) - max(hits) < unit.defense)
    return unit.defense - after.defense == sum(hits)


def _deaths_without_attack(targets: dict, gone: list[Unit]) -> int:
    return sum(1 for unit in gone if _killer(unit.key, {key: target for key, target in targets.items() if target is not None}, any_count=True) is None)


def _killer(key: Hashable, chosen: dict, any_count: bool = False) -> Hashable | None:
    """The follower that fought this one, when only one did (any_count: any of them)."""
    fought = [attacker for attacker, target in chosen.items() if target == key]
    if key in chosen and chosen[key] != LEADER:
        fought.append(chosen[key])
    return fought[0] if len(fought) == 1 or (any_count and fought) else None


def _unknown(unit: Unit) -> bool:
    return unit.attack is None or unit.defense is None


def _grew(before: Unit, after: Unit) -> bool:
    return after.attack != before.attack or after.defense > before.defense
