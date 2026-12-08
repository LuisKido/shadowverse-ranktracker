"""Turn a recording's screen-state timeline into the matches it contains.

Pure logic: the input is a sequence of (second, ScreenState) samples in time order.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field

from ranktracker.matches import Player, Result, TurnOrder
from ranktracker.vision.screen import ScreenState

DEFAULT_IDLE_GAP = 45.0
"""Seconds without any turn after which the open match is considered over.
Real matches are separated by more than a minute of menus and matchmaking."""

_TURN_PLAYER: dict[ScreenState, Player] = {
    ScreenState.MY_TURN: "me",
    ScreenState.OPPONENT_TURN: "opponent",
}
_RESULT: dict[ScreenState, Result] = {
    ScreenState.VICTORY: "win",
    ScreenState.DEFEAT: "loss",
}


@dataclass(frozen=True)
class DetectedTurn:
    player: Player
    number: int
    start: float


@dataclass(frozen=True)
class DetectedMatch:
    start: float
    end: float
    complete: bool
    """False when the recording started after the mulligan: turn order and turn
    numbers are unknown (numbers count from the first turn seen)."""
    turn_order: TurnOrder | None
    result: Result | None
    turns: list[DetectedTurn]


@dataclass
class _OpenMatch:
    start: float
    complete: bool
    last_activity: float
    turns: list[DetectedTurn] = field(default_factory=list)

    def add_turn_sample(self, second: float, player: Player) -> None:
        self.last_activity = second
        if self.turns and self.turns[-1].player == player:
            return
        number = sum(1 for turn in self.turns if turn.player == player) + 1
        self.turns.append(DetectedTurn(player=player, number=number, start=second))

    def close(self, result: Result | None, end: float) -> DetectedMatch:
        turn_order: TurnOrder | None = None
        if self.complete:
            turn_order = "first" if self.turns[0].player == "me" else "second"
        return DetectedMatch(
            start=self.start,
            end=end,
            complete=self.complete,
            turn_order=turn_order,
            result=result,
            turns=list(self.turns),
        )


def build_matches(
    samples: Iterable[tuple[float, ScreenState]], idle_gap: float = DEFAULT_IDLE_GAP
) -> list[DetectedMatch]:
    matches: list[DetectedMatch] = []
    open_match: _OpenMatch | None = None

    def close_open(result: Result | None, end: float | None = None) -> None:
        nonlocal open_match
        if open_match is not None and open_match.turns:
            matches.append(open_match.close(result, open_match.last_activity if end is None else end))
        open_match = None

    for second, state in samples:
        idle = open_match is not None and second - open_match.last_activity >= idle_gap
        if state is ScreenState.MULLIGAN:
            if open_match is None or idle:
                close_open(None)
                open_match = _OpenMatch(start=second, complete=True, last_activity=second)
        elif state in _TURN_PLAYER:
            if idle:
                close_open(None)
            if open_match is None:
                open_match = _OpenMatch(start=second, complete=False, last_activity=second)
            open_match.add_turn_sample(second, _TURN_PLAYER[state])
        elif state in _RESULT:
            if open_match is not None and open_match.turns:
                close_open(_RESULT[state], end=second)
    close_open(None)
    return matches
