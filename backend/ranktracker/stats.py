"""Winrate statistics over the closed matches.

Counting rules: only closed matches with a result count, and invalid matches never do.
The general winrate counts incomplete matches (it does not depend on the turn-by-turn
record); the per-card and mulligan statistics count only complete ones."""

from dataclasses import dataclass
from typing import Literal
from math import sqrt

from sqlalchemy import Engine, and_, case, func, select

from ranktracker.tables import cards, deck_list_cards, deck_lists, match_events, matches, mulligan_cards, opponent_tags
from ranktracker.play_points import MAX_PP
from ranktracker.tags import tag_key

Z_95 = 1.959963984540054
DEFAULT_SMALL_SAMPLE = 10
NOTABLE_DIFFERENCE = 0.05
NOTABLE_MIN_MATCHES = 20
"""A card's winrate stands out from its deck's by at least NOTABLE_DIFFERENCE, over at
least NOTABLE_MIN_MATCHES matches (Tieralis's rule)."""
PRIOR_MATCHES = 10

Phase = Literal["early", "mid", "late"]
PHASES: tuple[tuple[Phase, int], ...] = (("early", 1), ("mid", 4), ("late", 7))
"""Each phase of a match and the first turn of it, counted per player (ticket 25 of phase
2): with a few dozen matches, a single turn holds too few of them."""


def phase_of(turn_number: int) -> Phase:
    return next(phase for phase, first in reversed(PHASES) if turn_number >= first)
"""How many matches of the deck's winrate an adjusted winrate starts from: with few
matches it stays near the deck's, and moves away as they add up."""


@dataclass(frozen=True)
class Filters:
    """Shared by every statistic. None means no filter."""

    turn_order: str | None = None
    opponent_class_id: int | None = None
    deck_id: int | None = None
    deck_list_id: int | None = None
    mode: str | None = "ranked"
    format: str | None = "rotation"
    origin: Literal["all", "manual", "detected"] = "all"
    opponent_tag: str | None = None
    """Compared ignoring case and extra spaces, like every tag."""


@dataclass(frozen=True)
class Winrate:
    n: int
    wins: int
    winrate: float | None
    ci_low: float | None
    ci_high: float | None
    """The 95 % Wilson score interval."""
    small_sample: bool


@dataclass(frozen=True)
class OpponentClassWinrate(Winrate):
    opponent_class_id: int | None = None


@dataclass(frozen=True)
class TurnOrderWinrate(Winrate):
    turn_order: str = ""


@dataclass(frozen=True)
class OpponentTagWinrate(Winrate):
    tag: str = ""
    """As last written: "dragon rampa" and "Dragon rampa" are the same tag."""


@dataclass(frozen=True)
class VersusDeck:
    """A card's winrate against its deck's. It shows association, not cause: a card
    played on turn 3 may go with wins because that hand was already good."""

    adjusted: float | None
    """(wins + PRIOR_MATCHES x deck winrate) / (n + PRIOR_MATCHES)."""
    vs_deck: Literal["above", "below", "even"] | None
    notable: bool
    """At least NOTABLE_DIFFERENCE away, over NOTABLE_MIN_MATCHES or more."""


@dataclass(frozen=True)
class TurnPlayedWinrate(Winrate):
    turn_number: int = 0
    """My turn number (per player: my 3rd turn is 3)."""
    other_turns: Winrate | None = None
    """Matches where the card was played, but not on this turn."""
    versus: VersusDeck | None = None


@dataclass(frozen=True)
class PhasePlayedWinrate(Winrate):
    phase: Phase = "early"
    versus: VersusDeck | None = None


@dataclass(frozen=True)
class CardStats:
    base_card_id: int
    name: str
    cost: int
    played: Winrate
    """Matches where the card was played at least once."""
    not_played: Winrate
    """Matches where the card was in the list and was not played."""
    deck: Winrate
    """Matches of the decks that use it: lists that hold it, or where it was played
    (a generated card)."""
    played_vs_deck: VersusDeck
    by_turn: list[TurnPlayedWinrate]
    """By the turn it was played; a match counts once per turn it was played in."""
    by_phase: list[PhasePlayedWinrate]
    """By the phase it was played in; a match counts once per phase."""


@dataclass(frozen=True)
class CardStatsReport:
    cards: list[CardStats]
    """Most played first."""


@dataclass(frozen=True)
class MulliganCardStats:
    base_card_id: int
    name: str
    cost: int
    dealt: int
    """Matches where it was in the opening hand (two copies count once)."""
    kept: int
    """Of those, matches where at least one copy was kept."""
    keep_rate: float | None
    kept_winrate: Winrate
    returned_winrate: Winrate
    """Dealt and no copy kept."""
    in_hand: Winrate
    """In the hand after the mulligan: kept, or drawn as a replacement."""
    not_in_hand: Winrate
    """Its list held it, but it was not in the hand after the mulligan."""
    deck: Winrate
    """Every match whose list held it: the winrate in_hand is compared with."""
    adjusted: float | None
    """The in-hand winrate pulled towards the deck's while there are few matches."""
    vs_deck: Literal["above", "below", "even"] | None
    notable: bool
    """vs_deck differs by NOTABLE_DIFFERENCE or more over NOTABLE_MIN_MATCHES or more."""


@dataclass(frozen=True)
class MulliganReport:
    matches: Winrate
    """The matches counted: closed, complete and with their mulligan recorded."""
    cards: list[MulliganCardStats]
    """By cost, then name."""


@dataclass(frozen=True)
class OpponentTurnWinrate(Winrate):
    turn_number: int = 0
    """The opponent's turn number (their 3rd turn is 3)."""
    versus: VersusDeck | None = None
    """Against my winrate against that class."""


@dataclass(frozen=True)
class OpponentPhaseWinrate(Winrate):
    phase: Phase = "early"
    versus: VersusDeck | None = None
    """Against my winrate against that class."""


@dataclass(frozen=True)
class PhaseReached:
    phase: Phase
    n: int
    """Matches where the opponent had a turn in that phase."""


@dataclass(frozen=True)
class OpponentCardStats:
    """A card the opponent played, and how my matches went when they did."""

    base_card_id: int
    name: str
    cost: int
    seen: Winrate
    """My winrate in the matches where they played it (once per match)."""
    seen_rate: float
    """Of my matches against that class, the share where they played it."""
    versus: VersusDeck
    """Against my winrate against that class (vs_deck: above or below it)."""
    by_turn: list[OpponentTurnWinrate]
    by_phase: list[OpponentPhaseWinrate]
    """By the phase they played it in; a match counts once per phase."""


@dataclass(frozen=True)
class OpponentClassCards:
    opponent_class_id: int | None
    matches: Winrate
    """My winrate against the class: what each of its cards is compared with."""
    reached: list[PhaseReached]
    """How many of those matches got to each phase: what a share in a phase is of."""
    cards: list[OpponentCardStats]
    """Most seen first."""


@dataclass(frozen=True)
class OpponentCardsReport:
    classes: list[OpponentClassCards]
    """The class I faced most first; None is the matches whose class is unknown."""


@dataclass(frozen=True)
class MyTurnPlays:
    """What I played on each of my turns of a complete match (ticket 26 of phase 2)."""

    match_id: int
    won: bool
    turns_had: int
    """My turns in the match: the turns I played nothing on count too."""
    plays: dict[int, tuple[int, ...]]
    """By my turn number, the base card ids I played on it (not tokens), sorted; a card
    played twice is there twice. Turns with no plays are left out."""


@dataclass(frozen=True)
class WinrateStats:
    overall: Winrate
    by_opponent_class: list[OpponentClassWinrate]
    """Most played first; None is the matches whose opponent class is unknown."""
    by_turn_order: list[TurnOrderWinrate]
    by_opponent_tag: list[OpponentTagWinrate]
    """My matchups against each opponent tag (archetype), most played first; matches
    without a tag are left out."""


def wilson(wins: int, n: int, z: float = Z_95) -> tuple[float, float] | None:
    if n == 0:
        return None
    p = wins / n
    denominator = 1 + z * z / n
    center = p + z * z / (2 * n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (center - half) / denominator, (center + half) / denominator


def _winrate(results: list[str], small_sample: int) -> dict:
    n = len(results)
    wins = sum(1 for result in results if result == "win")
    interval = wilson(wins, n)
    return {
        "n": n,
        "wins": wins,
        "winrate": wins / n if n else None,
        "ci_low": interval[0] if interval else None,
        "ci_high": interval[1] if interval else None,
        "small_sample": n < small_sample,
    }


class Stats:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def winrate(self, filters: Filters, small_sample: int = DEFAULT_SMALL_SAMPLE) -> WinrateStats:
        query = _counted(
            select(matches.c.id, matches.c.result, matches.c.opponent_class_id, matches.c.turn_order), filters
        ).where(matches.c.record_status != "invalid")
        with self._engine.connect() as connection:
            rows = connection.execute(query).all()
            tags = connection.execute(
                select(opponent_tags.c.match_id, opponent_tags.c.tag, opponent_tags.c.tag_key)
                .where(opponent_tags.c.match_id.in_([row.id for row in rows]))
                .order_by(opponent_tags.c.match_id)
            ).all()

        result_of = {row.id: row.result for row in rows}
        by_tag: dict[str, list[str]] = {}
        tag_text: dict[str, str] = {}
        for row in tags:
            by_tag.setdefault(row.tag_key, []).append(result_of[row.match_id])
            tag_text[row.tag_key] = row.tag

        by_class: dict[int | None, list[str]] = {}
        by_order: dict[str, list[str]] = {}
        for row in rows:
            by_class.setdefault(row.opponent_class_id, []).append(row.result)
            by_order.setdefault(row.turn_order, []).append(row.result)
        return WinrateStats(
            overall=Winrate(**_winrate([row.result for row in rows], small_sample)),
            by_opponent_class=[
                OpponentClassWinrate(opponent_class_id=class_id, **_winrate(results, small_sample))
                for class_id, results in sorted(by_class.items(), key=lambda item: (-len(item[1]), item[0] is None, item[0] or 0))
            ],
            by_turn_order=[
                TurnOrderWinrate(turn_order=order, **_winrate(by_order[order], small_sample))
                for order in ("first", "second")
                if order in by_order
            ],
            by_opponent_tag=[
                OpponentTagWinrate(tag=tag_text[key], **_winrate(results, small_sample))
                for key, results in sorted(by_tag.items(), key=lambda item: (-len(item[1]), tag_text[item[0]].casefold()))
            ],
        )

    def cards(self, filters: Filters, small_sample: int = DEFAULT_SMALL_SAMPLE) -> CardStatsReport:
        counted = _counted(select(matches.c.id, matches.c.result, matches.c.deck_list_id), filters).where(
            matches.c.record_status == "complete"
        )
        with self._engine.connect() as connection:
            match_rows = connection.execute(counted).all()
            match_ids = [row.id for row in match_rows]
            plays = connection.execute(
                select(match_events.c.match_id, match_events.c.turn_number, cards.c.base_card_id)
                .join(cards, cards.c.card_id == match_events.c.card_id)
                .join(matches, matches.c.id == match_events.c.match_id)
                .where(
                    match_events.c.match_id.in_(match_ids),
                    match_events.c.player == "me",
                    match_events.c.kind == "card_play",
                    _counts_as_play(),
                )
                .distinct()
            ).all()
            in_lists = connection.execute(
                select(deck_list_cards.c.deck_list_id, cards.c.base_card_id)
                .join(cards, cards.c.card_id == deck_list_cards.c.card_id)
                .where(deck_list_cards.c.deck_list_id.in_({row.deck_list_id for row in match_rows}))
                .distinct()
            ).all()
            base_ids = {row.base_card_id for row in plays} | {row.base_card_id for row in in_lists}
            names = _names(connection, base_ids)

        result_of = {row.id: row.result for row in match_rows}
        lists_with: dict[int, set[int]] = {}
        for row in in_lists:
            lists_with.setdefault(row.base_card_id, set()).add(row.deck_list_id)
        played_in: dict[int, set[int]] = {}
        turns_of: dict[int, dict[int, set[int]]] = {}
        phases_of: dict[int, dict[Phase, set[int]]] = {}
        for row in plays:  # distinct match-card-turn
            played_in.setdefault(row.base_card_id, set()).add(row.match_id)
            turns_of.setdefault(row.base_card_id, {}).setdefault(row.turn_number, set()).add(row.match_id)
            phases_of.setdefault(row.base_card_id, {}).setdefault(phase_of(row.turn_number), set()).add(row.match_id)
        list_of = {row.id: row.deck_list_id for row in match_rows}

        def winrate(match_ids) -> Winrate:
            return Winrate(**_winrate([result_of[match_id] for match_id in match_ids], small_sample))

        report = []
        for base_id in base_ids:
            played = played_in.get(base_id, set())
            lists = lists_with.get(base_id, set())
            not_played = [row.result for row in match_rows if row.deck_list_id in lists and row.id not in played]
            deck_lists_using = lists | {list_of[match_id] for match_id in played}
            deck = winrate(row.id for row in match_rows if row.deck_list_id in deck_lists_using)
            played_winrate = winrate(played)
            name, cost = names.get(base_id, (str(base_id), 0))
            report.append(
                CardStats(
                    base_card_id=base_id,
                    name=name,
                    cost=cost,
                    played=played_winrate,
                    not_played=Winrate(**_winrate(not_played, small_sample)),
                    deck=deck,
                    played_vs_deck=_versus(played_winrate, deck),
                    by_turn=[
                        TurnPlayedWinrate(
                            turn_number=turn,
                            other_turns=winrate(played - matches_on_turn),
                            versus=_versus(winrate(matches_on_turn), deck),
                            **_winrate([result_of[match_id] for match_id in matches_on_turn], small_sample),
                        )
                        for turn, matches_on_turn in sorted(turns_of.get(base_id, {}).items())
                    ],
                    by_phase=[
                        PhasePlayedWinrate(
                            phase=phase,
                            versus=_versus(winrate(phases_of[base_id][phase]), deck),
                            **_winrate([result_of[match_id] for match_id in phases_of[base_id][phase]], small_sample),
                        )
                        for phase, _ in PHASES
                        if phase in phases_of.get(base_id, {})
                    ],
                )
            )
        report.sort(key=lambda card: (-card.played.n, card.cost, card.name))
        return CardStatsReport(cards=report)

    def my_turn_plays(self, filters: Filters) -> list[MyTurnPlays]:
        """The plays that count (_counts_as_play), by match and turn, of the complete matches."""
        counted = _counted(select(matches.c.id, matches.c.result, matches.c.turn_order, matches.c.turn_index), filters).where(
            matches.c.record_status == "complete"
        )
        with self._engine.connect() as connection:
            match_rows = connection.execute(counted).all()
            plays = connection.execute(
                select(match_events.c.match_id, match_events.c.turn_number, cards.c.base_card_id)
                .join(cards, cards.c.card_id == match_events.c.card_id)
                .join(matches, matches.c.id == match_events.c.match_id)
                .where(
                    match_events.c.match_id.in_([row.id for row in match_rows]),
                    match_events.c.player == "me",
                    match_events.c.kind == "card_play",
                    cards.c.is_token.is_(False),
                    _counts_as_play(),
                )
            ).all()
        by_match: dict[int, dict[int, list[int]]] = {}
        for row in plays:
            by_match.setdefault(row.match_id, {}).setdefault(row.turn_number, []).append(row.base_card_id)
        result = []
        for row in match_rows:
            turns = by_match.get(row.id, {})
            result.append(
                MyTurnPlays(
                    match_id=row.id,
                    won=row.result == "win",
                    turns_had=max([_turns_had(row.turn_order, row.turn_index, "me"), *turns]),
                    plays={turn: tuple(sorted(cards_played)) for turn, cards_played in turns.items()},
                )
            )
        return result

    def opponent_cards(self, filters: Filters, small_sample: int = DEFAULT_SMALL_SAMPLE) -> OpponentCardsReport:
        """Like the general winrate, incomplete matches count: recording the opponent is
        optional, so a card counts where it was recorded."""
        counted = _counted(
            select(matches.c.id, matches.c.result, matches.c.opponent_class_id, matches.c.turn_order, matches.c.turn_index), filters
        ).where(matches.c.record_status != "invalid")
        with self._engine.connect() as connection:
            match_rows = connection.execute(counted).all()
            plays = connection.execute(
                select(match_events.c.match_id, match_events.c.turn_number, cards.c.base_card_id)
                .join(cards, cards.c.card_id == match_events.c.card_id)
                .join(matches, matches.c.id == match_events.c.match_id)
                .where(
                    match_events.c.match_id.in_([row.id for row in match_rows]),
                    match_events.c.player == "opponent",
                    match_events.c.kind == "card_play",
                    _counts_as_play(),
                )
                .distinct()
            ).all()
            names = _names(connection, {row.base_card_id for row in plays})

        result_of = {row.id: row.result for row in match_rows}
        class_of = {row.id: row.opponent_class_id for row in match_rows}
        seen_in: dict[tuple[int | None, int], set[int]] = {}
        turns_of: dict[tuple[int | None, int], dict[int, set[int]]] = {}
        phases_of: dict[tuple[int | None, int], dict[Phase, set[int]]] = {}
        last_turn = {row.id: _turns_had(row.turn_order, row.turn_index, "opponent") for row in match_rows}
        for row in plays:  # distinct match-card-turn
            key = (class_of[row.match_id], row.base_card_id)
            seen_in.setdefault(key, set()).add(row.match_id)
            turns_of.setdefault(key, {}).setdefault(row.turn_number, set()).add(row.match_id)
            phases_of.setdefault(key, {}).setdefault(phase_of(row.turn_number), set()).add(row.match_id)
            last_turn[row.match_id] = max(last_turn[row.match_id], row.turn_number)  # a match recorded without its turns
        against: dict[int | None, set[int]] = {}
        for row in match_rows:
            against.setdefault(row.opponent_class_id, set()).add(row.id)

        def winrate(match_ids) -> Winrate:
            return Winrate(**_winrate([result_of[match_id] for match_id in match_ids], small_sample))

        classes = []
        for class_id, class_matches in sorted(against.items(), key=lambda item: (-len(item[1]), item[0] is None, item[0] or 0)):
            baseline = winrate(class_matches)
            class_cards = []
            for (card_class, base_id), seen in seen_in.items():
                if card_class != class_id:
                    continue
                seen_winrate = winrate(seen)
                name, cost = names.get(base_id, (str(base_id), 0))
                class_cards.append(
                    OpponentCardStats(
                        base_card_id=base_id,
                        name=name,
                        cost=cost,
                        seen=seen_winrate,
                        seen_rate=len(seen) / len(class_matches),
                        versus=_versus(seen_winrate, baseline),
                        by_turn=[
                            OpponentTurnWinrate(
                                turn_number=turn,
                                versus=_versus(winrate(on_turn), baseline),
                                **_winrate([result_of[match_id] for match_id in on_turn], small_sample),
                            )
                            for turn, on_turn in sorted(turns_of[(card_class, base_id)].items())
                        ],
                        by_phase=[
                            OpponentPhaseWinrate(
                                phase=phase,
                                versus=_versus(winrate(phases_of[(card_class, base_id)][phase]), baseline),
                                **_winrate([result_of[match_id] for match_id in phases_of[(card_class, base_id)][phase]], small_sample),
                            )
                            for phase, _ in PHASES
                            if phase in phases_of[(card_class, base_id)]
                        ],
                    )
                )
            class_cards.sort(key=lambda card: (-card.seen.n, card.cost, card.name))
            reached = [
                PhaseReached(phase=phase, n=sum(1 for match_id in class_matches if last_turn[match_id] >= first))
                for phase, first in PHASES
            ]
            classes.append(OpponentClassCards(opponent_class_id=class_id, matches=baseline, reached=reached, cards=class_cards))
        return OpponentCardsReport(classes=classes)

    def mulligan(self, filters: Filters, small_sample: int = DEFAULT_SMALL_SAMPLE) -> MulliganReport:
        counted = _counted(select(matches.c.id, matches.c.result, matches.c.deck_list_id), filters).where(
            matches.c.record_status == "complete",
            matches.c.id.in_(select(mulligan_cards.c.match_id)),
        )
        with self._engine.connect() as connection:
            match_rows = connection.execute(counted).all()
            hands = connection.execute(
                select(mulligan_cards.c.match_id, mulligan_cards.c.role, mulligan_cards.c.kept, cards.c.base_card_id)
                .join(cards, cards.c.card_id == mulligan_cards.c.card_id)
                .where(mulligan_cards.c.match_id.in_([row.id for row in match_rows]))
            ).all()
            in_lists = connection.execute(
                select(deck_list_cards.c.deck_list_id, cards.c.base_card_id)
                .join(cards, cards.c.card_id == deck_list_cards.c.card_id)
                .where(deck_list_cards.c.deck_list_id.in_({row.deck_list_id for row in match_rows}))
                .distinct()
            ).all()
            names = _names(connection, {row.base_card_id for row in hands})

        result_of = {row.id: row.result for row in match_rows}
        dealt: dict[int, set[int]] = {}
        kept: dict[int, set[int]] = {}
        in_hand: dict[int, set[int]] = {}
        for row in hands:
            if row.role == "opening":
                dealt.setdefault(row.base_card_id, set()).add(row.match_id)
            if row.kept or row.role == "replacement":
                in_hand.setdefault(row.base_card_id, set()).add(row.match_id)
                if row.kept:
                    kept.setdefault(row.base_card_id, set()).add(row.match_id)
        lists_with: dict[int, set[int]] = {}
        for row in in_lists:
            lists_with.setdefault(row.base_card_id, set()).add(row.deck_list_id)

        def winrate(match_ids) -> Winrate:
            return Winrate(**_winrate([result_of[match_id] for match_id in match_ids], small_sample))

        report = []
        for base_id in dealt.keys() | in_hand.keys():
            lists = lists_with.get(base_id, set())
            hand = in_hand.get(base_id, set())
            deck = {row.id for row in match_rows if row.deck_list_id in lists} | hand
            card_dealt, card_kept = dealt.get(base_id, set()), kept.get(base_id, set())
            in_hand_winrate, deck_winrate = winrate(hand), winrate(deck)
            versus = _versus(in_hand_winrate, deck_winrate)
            name, cost = names.get(base_id, (str(base_id), 0))
            report.append(
                MulliganCardStats(
                    base_card_id=base_id,
                    name=name,
                    cost=cost,
                    dealt=len(card_dealt),
                    kept=len(card_kept),
                    keep_rate=len(card_kept) / len(card_dealt) if card_dealt else None,
                    kept_winrate=winrate(card_kept),
                    returned_winrate=winrate(card_dealt - card_kept),
                    in_hand=in_hand_winrate,
                    not_in_hand=winrate(deck - hand),
                    deck=deck_winrate,
                    adjusted=versus.adjusted,
                    vs_deck=versus.vs_deck,
                    notable=versus.notable,
                )
            )
        report.sort(key=lambda card: (card.cost, card.name))
        return MulliganReport(matches=winrate(result_of), cards=report)


def _names(connection, base_ids: set[int]) -> dict[int, tuple[str, int]]:
    """Name and cost of each base card; the base print's name wins over a reprint's."""
    prints = connection.execute(
        select(cards.c.card_id, cards.c.base_card_id, cards.c.name, cards.c.cost).where(cards.c.base_card_id.in_(base_ids))
    ).all()
    names: dict[int, tuple[str, int]] = {}
    for row in prints:
        if row.base_card_id not in names or row.card_id == row.base_card_id:
            names[row.base_card_id] = (row.name, row.cost)
    return names


def _versus(card: Winrate, deck: Winrate) -> VersusDeck:
    vs_deck, notable = _compared(card, deck)
    adjusted = (
        None
        if card.n == 0 or deck.winrate is None
        else (card.wins + PRIOR_MATCHES * deck.winrate) / (card.n + PRIOR_MATCHES)
    )
    return VersusDeck(adjusted=adjusted, vs_deck=vs_deck, notable=notable)


def _compared(card: Winrate, deck: Winrate) -> tuple[Literal["above", "below", "even"] | None, bool]:
    if card.winrate is None or deck.winrate is None:
        return None, False
    difference = card.winrate - deck.winrate
    if abs(difference) < 1e-9:
        return "even", False
    notable = abs(difference) >= NOTABLE_DIFFERENCE - 1e-9 and card.n >= NOTABLE_MIN_MATCHES
    return ("above" if difference > 0 else "below"), notable


def _counts_as_play():
    """The card plays that count: the game also shows a card enlarged when it is not
    played, and the detector reads that as a play. So a play its player could not pay
    (ranktracker.play_points) does not count, nor does a Fusion or a play that may be one
    (ranktracker.fusion). Needs match_events joined with cards and matches."""
    goes_second = case(
        (and_(match_events.c.player == "me", matches.c.turn_order == "second"), 1),
        (and_(match_events.c.player == "opponent", matches.c.turn_order == "first"), 1),
        else_=0,
    )
    return and_(cards.c.cost <= func.min(match_events.c.turn_number, MAX_PP) + goes_second, match_events.c.fusion.is_(None))


def _turns_had(turn_order: str, turn_index: int, player: str) -> int:
    """How many turns `player` had once a match got to turn_index (turns alternate, the
    player going first has the even indices)."""
    goes_first = (player == "me") == (turn_order == "first")
    return (turn_index + 2) // 2 if goes_first else (turn_index + 1) // 2


def _counted(query, filters: Filters):
    """`query` over the closed matches with a result that `filters` keeps."""
    query = query.join(deck_lists, deck_lists.c.id == matches.c.deck_list_id).where(
        matches.c.closed_at.is_not(None), matches.c.result.is_not(None)
    )
    if filters.origin != "all":
        query = query.where(matches.c.detected.is_(filters.origin == "detected"))
    for column, value in (
        (matches.c.turn_order, filters.turn_order),
        (matches.c.opponent_class_id, filters.opponent_class_id),
        (deck_lists.c.deck_id, filters.deck_id),
        (matches.c.deck_list_id, filters.deck_list_id),
        (matches.c.mode, filters.mode),
        (matches.c.format, filters.format),
    ):
        if value is not None:
            query = query.where(column == value)
    if filters.opponent_tag is not None and filters.opponent_tag.strip():
        tagged = select(opponent_tags.c.match_id).where(opponent_tags.c.tag_key == tag_key(filters.opponent_tag))
        query = query.where(matches.c.id.in_(tagged))
    return query
