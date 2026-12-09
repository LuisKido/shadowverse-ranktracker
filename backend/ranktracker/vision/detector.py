"""Feed frames one by one, from a video or a live capture, and get the matches.

Keeps the screen states and card sightings seen so far and rebuilds the matches from
them with the pure timeline logic, so a recording and a live session behave the same."""

from dataclasses import replace
from typing import Protocol

import numpy as np

from ranktracker.vision.card_reader import CardSighting
from ranktracker.vision.cards import MatchedCard
from ranktracker.vision.mulligan import MulliganSnapshot, Row, build_dealt, build_mulligan, mulligan_problem
from ranktracker.vision.plays import attach_plays
from ranktracker.vision.report import PLAYER_LABEL, RESULT_LABEL, TURN_ORDER_LABEL, clock, mulligan_text
from ranktracker.vision.screen import ScreenState
from ranktracker.vision.timeline import DEFAULT_IDLE_GAP, DetectedMatch, build_matches

READ_CARDS_IN = {ScreenState.MY_TURN, ScreenState.OPPONENT_TURN}
"""Card names are read only while the turn button is visible: menus, the mulligan
and result screens show card names too."""
READ_TARGET_PANEL_IN = {ScreenState.UNKNOWN}
"""While a Fanfare waits for its target (Odin) the screen dims and the turn button is
not recognized: only the target panel, which nothing else shows, is read then."""

TURN_STATES = {
    ScreenState.MY_TURN, ScreenState.OPPONENT_TURN, ScreenState.MY_TURN_START, ScreenState.OPPONENT_TURN_START,
}
MULLIGAN_MAX_SECONDS = 60.0
"""The mulligan rows are read from the mulligan screen until the first turn, at most
this long after the mulligan screen was last seen (the replacements arrive after it)."""


class Classifier(Protocol):
    def classify(self, frame_bgr: np.ndarray) -> ScreenState: ...


class CardReader(Protocol):
    def see(self, frame_bgr: np.ndarray) -> CardSighting: ...

    def read_target_panel(self, frame_bgr: np.ndarray) -> MatchedCard | None: ...


class MulliganRowsReader(Protocol):
    def read(self, frame_bgr: np.ndarray) -> tuple[Row, Row]: ...


class MatchDetector:
    def __init__(
        self,
        classifier: Classifier,
        card_reader: CardReader | None,
        idle_gap: float = DEFAULT_IDLE_GAP,
        mulligan_reader: MulliganRowsReader | None = None,
    ) -> None:
        self._classifier = classifier
        self._card_reader = card_reader
        self._mulligan_reader = mulligan_reader
        self._mulligan_seen: float | None = None  # last mulligan screen of the current mulligan
        self._mulligan_start = 0.0  # first mulligan screen of the current mulligan
        self._snapshots: list[MulliganSnapshot] = []
        self._idle_gap = idle_gap
        self._samples: list[tuple[float, ScreenState]] = []
        self._sightings: list[tuple[float, MatchedCard | None]] = []
        self._added: list[tuple[float, MatchedCard | None]] = []  # cards on their way to my hand

    def feed(self, second: float, frame_bgr: np.ndarray) -> ScreenState:
        state = self._classifier.classify(frame_bgr)
        self._samples.append((second, state))
        if self._card_reader is not None and state in READ_CARDS_IN:
            sighting = self._card_reader.see(frame_bgr)
            self._sightings.append((second, sighting.play))
            self._added.append((second, sighting.added))
        elif self._card_reader is not None and state in READ_TARGET_PANEL_IN:
            self._sightings.append((second, self._card_reader.read_target_panel(frame_bgr)))
        self._read_mulligan(second, state, frame_bgr)
        return state

    def _read_mulligan(self, second: float, state: ScreenState, frame_bgr: np.ndarray) -> None:
        if self._mulligan_reader is None:
            return
        if state is ScreenState.MULLIGAN:
            if self._mulligan_seen is None:
                self._mulligan_start = second
            self._mulligan_seen = second
        elif state in TURN_STATES or (
            self._mulligan_seen is not None and second - self._mulligan_seen > MULLIGAN_MAX_SECONDS
        ):
            self._mulligan_seen = None
        if self._mulligan_seen is None:
            return
        keep, change = self._mulligan_reader.read(frame_bgr)
        self._snapshots.append(
            MulliganSnapshot(second=second, choosing=state is ScreenState.MULLIGAN, keep=keep, change=change)
        )

    def dealt(self) -> list[MatchedCard] | None:
        """The 4 cards dealt in the mulligan being chosen right now, or None (no mulligan
        going on, or not all four read yet)."""
        if self._mulligan_reader is None or self._mulligan_seen is None:
            return None
        return build_dealt([s for s in self._snapshots if s.second >= self._mulligan_start])

    def matches(self) -> list[DetectedMatch]:
        matches = attach_plays(build_matches(self._samples, idle_gap=self._idle_gap), self._sightings, self._added)
        return [self._with_mulligan(match) for match in matches]

    def _with_mulligan(self, match: DetectedMatch) -> DetectedMatch:
        if not match.complete or not match.turns:
            return match
        first_turn = match.turns[0].start
        snapshots = [s for s in self._snapshots if match.start <= s.second < first_turn]
        mulligan = build_mulligan(snapshots)
        problem = mulligan_problem(snapshots) if mulligan is None and self._mulligan_reader is not None else None
        return replace(match, mulligan=mulligan, mulligan_problem=problem)

    def pop_finished(self) -> list[DetectedMatch]:
        """Matches that ended (with a result, or idle for long), each handed over once.
        What was fed up to their end is forgotten, so a live session stays light."""
        if not self._samples:
            return []
        latest = self._samples[-1][0]
        finished = [
            match
            for match in self.matches()
            if match.result is not None or latest - match.end >= self._idle_gap
        ]
        if finished:
            end = finished[-1].end
            self._samples = [sample for sample in self._samples if sample[0] > end]
            self._sightings = [sighting for sighting in self._sightings if sighting[0] > end]
            self._added = [sighting for sighting in self._added if sighting[0] > end]
            self._snapshots = [snapshot for snapshot in self._snapshots if snapshot.second > end]
        return finished


def new_events(matches: list[DetectedMatch], seen: set) -> list[str]:
    """Lines for what appeared since the last call (turns, plays, results), in order.
    `seen` keeps what was already reported between calls."""
    events: list[tuple[float, str]] = []

    def report(key: tuple, second: float, text: str) -> None:
        if key not in seen:
            seen.add(key)
            events.append((second, f"{clock(second)} {text}"))

    for match in matches:
        report(("match", match.start), match.start, "Partida nueva")
        if match.mulligan is None and match.mulligan_problem and match.turns:
            # At the first turn, when nothing more will be read; reported before it (the sort is stable).
            report(("mulligan", match.start), match.turns[0].start, f"Mulligan sin leer: {match.mulligan_problem}")
        for index, turn in enumerate(match.turns):
            order = f" (vas {TURN_ORDER_LABEL[match.turn_order]})" if index == 0 and match.turn_order else ""
            report(("turn", match.start, turn.player, turn.number), turn.start, f"{PLAYER_LABEL[turn.player]} T{turn.number}{order}")
        for play in match.plays:
            text = f"  {play.name}" if play.kind == "card_play" else f"  + {play.name} a tu mano"
            report(("play", match.start, play.second, play.card_id, play.kind), play.second, text)
        if match.mulligan:
            report(("mulligan", match.start), match.mulligan.second, f"Mulligan: {mulligan_text(match.mulligan)}")

        if match.result:
            report(("result", match.start), match.end, RESULT_LABEL[match.result])
    events.sort(key=lambda event: event[0])
    return [text for _, text in events]

