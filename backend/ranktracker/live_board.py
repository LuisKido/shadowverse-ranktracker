"""The live board of the match in progress (ticket 12 of phase 2): what a coach would
look at during the match. The field as `live` reads it, what this opponent tends to play
on their next turn, and my cards that go with winning on my turn.

The field lives in memory, like the live mulligan: it only matters while the match is
being played."""

import math
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from dataclasses import field as dataclass_field

from collections import Counter
from itertools import product
from typing import Literal

from ranktracker.card_effects import CardEffects
from ranktracker.catalog import Card
from ranktracker.live_mulligan import LEAN_MIN_MATCHES, Leaning, leaning
from ranktracker.matches import Match
from ranktracker.play_points import goes_second, max_play_points
from ranktracker.stats import DEFAULT_SMALL_SAMPLE, CardStats, Filters, MyTurnPlays, Phase, Stats, VersusDeck, Winrate, phase_of

MAX_OPPONENT_PLAYS = 5


@dataclass(frozen=True)
class BoardFollower:
    name: str | None
    attack: int | None
    defense: int | None
    """None: not read (shown as "?", never guessed)."""


@dataclass(frozen=True)
class BoardField:
    opponent_leader: int | None
    my_leader: int | None
    opponent: list[BoardFollower]
    me: list[BoardFollower]
    """Left to right, as on the screen."""
    age_seconds: float = 0.0
    """How long ago live sent it."""


class LiveField:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._field: BoardField | None = None
        self._since = 0.0

    def set(self, field: BoardField) -> None:
        self._field, self._since = field, self._clock()

    def clear(self) -> None:
        self._field = None

    def current(self) -> BoardField | None:
        if self._field is None:
            return None
        return BoardField(
            opponent_leader=self._field.opponent_leader,
            my_leader=self._field.my_leader,
            opponent=self._field.opponent,
            me=self._field.me,
            age_seconds=round(self._clock() - self._since, 1),
        )


@dataclass(frozen=True)
class ReadHandCard:
    card_id: int | None
    """None: live found the card but not which one it is."""
    cost: int | None
    """As shown, maybe reduced; None if not read."""
    doubtful: bool = False
    """card_id is the likeliest card, not clearly it."""


@dataclass(frozen=True)
class ReadHand:
    """My hand as live reads it on the screen (ticket 14 of phase 2)."""

    count: int | None
    """What the game's hand counter says: more than the cards found are cards not seen."""
    cards: list[ReadHandCard]
    """Left to right, as on the screen."""
    my_turn: bool = True
    """Read during my turn."""
    age_seconds: float = 0.0


class LiveHand:
    """My hand as live last read it: in memory, like the field."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._hand: ReadHand | None = None
        self._since = 0.0

    def set(self, hand: ReadHand) -> None:
        self._hand, self._since = hand, self._clock()

    def clear(self) -> None:
        self._hand = None

    def current(self) -> ReadHand | None:
        if self._hand is None:
            return None
        return replace(self._hand, age_seconds=round(self._clock() - self._since, 1))


@dataclass(frozen=True)
class OpponentPlay:
    base_card_id: int
    name: str
    cost: int
    seen_in_phase: int
    """Matches against the class (and tag) where they played it in this phase of the match."""
    share: float
    """Of those matches that reached this phase."""
    winrate: Winrate
    """Mine, in the matches where they played it in this phase."""
    versus: VersusDeck | None
    played_this_match: bool


@dataclass(frozen=True)
class OpponentOutlook:
    opponent_class_id: int | None
    """None until the class is known: then there are no likely plays."""
    tag: str | None
    """The opponent tag of the match, when it narrows the history."""
    turn_number: int
    """Their turn being played, or their next one."""
    phase: Phase
    """The phase of the match of that turn (ticket 25 of phase 2)."""
    play_points: int
    """The most they can spend on that turn: their likely plays cost no more."""
    matches: Winrate
    """My matches against the class (and tag)."""
    reached: int
    """Of those, the ones where they got to this phase: what the shares are of."""
    plays: list[OpponentPlay]
    """Most frequent in that phase first, then cheapest."""


Play = Literal["play", "hold", "lean_play", "lean_hold", "no_difference", "few_data"]
_PLAY: dict[Leaning, Play] = {
    "above": "play",
    "below": "hold",
    "lean_above": "lean_play",
    "lean_below": "lean_hold",
    "even": "no_difference",
    "few_data": "few_data",
}


CardScope = Literal["turn", "phase"]


@dataclass(frozen=True)
class MyCardOnTurn:
    base_card_id: int
    name: str
    cost: int
    copies: int
    """In the hand (known hand), or left in the deck (cards I may have drawn)."""
    played_then: Winrate | None
    """Mine, in the matches where I played it on this turn (scope "turn") or, with fewer
    than MIN_TURN_MATCHES of those, in this phase of the match; None if never."""
    deck: Winrate | None
    """Mine, in the matches of decks that carry it."""
    adjusted: float | None
    suggestion: Play
    """Play it or hold it this turn, from how playing it then went."""
    scope: CardScope = "phase"
    score: int | None = None
    """Points above (or below) my winrate with decks that carry it when I play it then:
    the adjusted winrate minus the deck's, x 100 (ticket 30 of phase 2). None if played
    then in fewer than LEAN_MIN_MATCHES matches (ticket 31)."""
    hand_chance: float | None = None
    draw_chance: float | None = None
    """For a card I may have drawn: as its DeckCard says. None for the known hand."""
    doubtful: bool = False
    """In my hand as read, as the likeliest card, not clearly it."""


OPENING_HAND = 4
"""Cards dealt before the mulligan (ranktracker.vision.mulligan uses the same)."""


@dataclass(frozen=True)
class DeckCard:
    base_card_id: int
    name: str
    cost: int
    copies_left: int
    """Copies not seen leave the deck: in the deck, or among the unknown cards in my hand."""
    draw_chance: float | None
    """Of drawing one next: copies_left / (cards in the deck + unknown cards in my hand),
    the cards not seen. None when there are none."""
    hand_chance: float | None
    """Of holding at least one among the unknown cards in my hand (ticket 24 of phase 2):
    drawn without replacement from the cards not seen. None when there are none."""


@dataclass(frozen=True)
class DeckState:
    """My deck as far as the record shows (ticket 13 of phase 2). Draws by effects are
    not seen, so the numbers are approximate."""

    total: int
    """Cards in my list."""
    draws: int
    """One at the start of each of my turns, except my turn 1 going first."""
    effect_draws: int
    """Drawn by effects: what card_effects.json says the cards I played draw (and search
    by type), plus what shows otherwise: more drawn cards played than draws."""
    in_deck: int
    unknown_in_hand: int
    """Cards drawn that I have not played (or the opening hand, without a mulligan)."""
    over_copies: list[str]
    """Cards played more times than my list holds: the extra plays are not counted (the
    game shows some cards enlarged when they are not played, like a Fusion)."""
    without_effects: list[str]
    """Cards of my list card_effects.json says nothing about: what they draw is only
    noticed when it is played."""
    cards: list[DeckCard]
    """Cards with copies left, cheapest first."""


FIELD_PLACES = 5
"""Followers and amulets a side of the field holds."""
SPELL = 4
"""Card type of a spell: the only one that takes no place on the field."""
MAX_LIKELY_PLANS = 2
MAX_USUAL_PLANS = 3
MIN_TURN_MATCHES = 5
"""Fewer matches got to my turn than this: the usual plays come from my turns of the phase."""
PlanSource = Literal["turn", "phase", "cost"]


@dataclass(frozen=True)
class PlanCard:
    base_card_id: int
    name: str
    cost: int
    known: bool
    """In the hand I know I hold; otherwise a card I may hold, with hand_chance."""
    hand_chance: float | None


@dataclass(frozen=True)
class PlayPlan:
    """Cards to play together this turn (ticket 25 of phase 2), within my play points and
    the free places on my field. Base costs only: no enhance, no reductions."""

    cards: list[PlanCard]
    """Cheapest first."""
    play_points: int
    """What it spends."""
    chance: float
    """1 with the cards I know I hold; otherwise the chance I hold its one unknown card."""
    edge: float
    """The sum, over its cards with data, of how much better than usual playing them in
    this phase went: adjusted minus my winrate with decks that carry them."""
    times: int | None = None
    """For a usual play (ticket 26 of phase 2): the times I played exactly these cards
    (plans_of says out of how many); None for a plan by cost."""
    wins: int | None = None


@dataclass(frozen=True)
class MyOutlook:
    turn_number: int
    """My turn being played, or my next one."""
    phase: Phase
    play_points: int
    """The most I can spend on it, the extra one included."""
    extra_play_point: bool
    """Whether play_points counts the extra one of the player going second."""
    mulligan_known: bool
    """Whether the match has its mulligan: without it, the known hand is only the cards added."""
    hand: list[MyCardOnTurn]
    """What I know I hold: my hand as live read it on the screen (cost as shown), or
    without a reading, the hand after the mulligan, plus the cards added to my hand,
    minus the cards I played (ordinary draws are not detected)."""
    playable: list[MyCardOnTurn]
    """The rest of my list I can pay this turn: cards I may have drawn. Best first."""
    deck: DeckState
    plans: list[PlayPlan]
    """What I usually play on this turn with this deck (plans_source "turn", or "phase"
    with fewer than MIN_TURN_MATCHES matches on it), the ones I can play for sure first;
    without any I can play, by cost ("cost"): the plan that spends the most play points
    with the cards I know I hold, then up to MAX_LIKELY_PLANS that spend more with one
    card I may hold."""
    plans_source: PlanSource
    plans_of: int
    """What the usual plays' times are out of: matches that got to the turn, or my turns
    of the phase I played something on. 0 for plans by cost."""
    hand_read: bool = False
    """Whether hand comes from live's reading of the screen."""
    hand_age_seconds: float | None = None
    """How long ago live read it."""
    unread: list[int | None] = dataclass_field(default_factory=list)
    """The cards in my hand live could not tell, by their cost as shown (None: not read,
    or not even seen: the hand counter says more than the cards found)."""


@dataclass(frozen=True)
class Rival:
    """The opponent as the VS screen showed them, and how I did against them before
    (ticket 32 of phase 2)."""

    name: str
    points: int | None
    """Their PM."""
    my_points: int | None
    wins: int
    losses: int


@dataclass(frozen=True)
class LiveBoard:
    match_id: int
    field: BoardField | None
    opponent: OpponentOutlook
    mine: MyOutlook
    rival: Rival | None = None
    """None when live did not see the VS screen."""


def build_board(
    match: Match,
    field: BoardField | None,
    stats: Stats,
    known: dict[int, Card],
    small_sample: int = DEFAULT_SMALL_SAMPLE,
    effects: dict[int, CardEffects] | None = None,
    hand: ReadHand | None = None,
    record_against: tuple[int, int] = (0, 0),
) -> LiveBoard:
    """known: the catalog cards of the match's events, mulligan and read hand, and of the
    cards their effects generate, by card id. effects: card_effects.json, by base card id.
    hand: my hand as live read it, if it did. record_against: (wins, losses) in my earlier
    matches against the opponent named on the VS screen."""
    rival = None
    if match.opponent_name is not None:
        rival = Rival(match.opponent_name, match.opponent_points, match.my_points, *record_against)
    base_of = {card_id: card.base_card_id for card_id, card in known.items()}
    return LiveBoard(
        match_id=match.id,
        field=field,
        opponent=_opponent(match, stats, base_of, small_sample),
        mine=_mine(match, field, stats, known, small_sample, effects or {}, hand),
        rival=rival,
    )


def _turn_of(match: Match, player: str) -> int:
    """`player`'s turn being played, or their next one."""
    played = sum(1 for turn in match.turns if turn.player == player)
    return match.current_turn.number if match.current_turn.player == player else played + 1


def _opponent(match: Match, stats: Stats, base_of: dict[int, int], small_sample: int) -> OpponentOutlook:
    turn = _turn_of(match, "opponent")
    phase = phase_of(turn)
    pp = max_play_points(turn, "opponent", match.turn_order)
    class_id = match.opponent_class_id
    empty = Winrate(n=0, wins=0, winrate=None, ci_low=None, ci_high=None, small_sample=True)

    def outlook(tag: str | None, matches: Winrate, reached: int, plays: list[OpponentPlay]) -> OpponentOutlook:
        return OpponentOutlook(
            opponent_class_id=class_id, tag=tag, turn_number=turn, phase=phase, play_points=pp, matches=matches, reached=reached, plays=plays
        )

    if class_id is None:
        return outlook(None, empty, 0, [])
    tag = match.opponent_tags[0] if match.opponent_tags else None
    filters = Filters(opponent_class_id=class_id, mode=match.mode, format=match.format, opponent_tag=tag)
    entry = next((entry for entry in stats.opponent_cards(filters, small_sample).classes if entry.opponent_class_id == class_id), None)
    if entry is None:
        return outlook(tag, empty, 0, [])
    reached = next(each.n for each in entry.reached if each.phase == phase)
    played = {
        base_of.get(event.card_id)
        for event in match.events
        if event.player == "opponent" and event.kind == "card_play" and event.doubt is None
    }
    plays = []
    for card in entry.cards:
        in_phase = next((each for each in card.by_phase if each.phase == phase), None)
        if in_phase is None or card.cost > pp or reached == 0:
            continue
        plays.append(
            OpponentPlay(
                base_card_id=card.base_card_id,
                name=card.name,
                cost=card.cost,
                seen_in_phase=in_phase.n,
                share=in_phase.n / reached,
                winrate=_plain(in_phase),
                versus=in_phase.versus,
                played_this_match=card.base_card_id in played,
            )
        )
    plays.sort(key=lambda play: (-play.seen_in_phase, play.cost, play.name))
    return outlook(tag, entry.matches, reached, plays[:MAX_OPPONENT_PLAYS])


def _mine(
    match: Match,
    field: BoardField | None,
    stats: Stats,
    known: dict[int, Card],
    small_sample: int,
    effects: dict[int, CardEffects],
    read_hand: ReadHand | None = None,
) -> MyOutlook:
    turn = _turn_of(match, "me")
    # Every deck of mine that carries a card counts, as in the live mulligan: a new
    # version of a deck starts with no matches of its own.
    by_base = {card.base_card_id: card for card in stats.cards(Filters(mode=match.mode, format=match.format), small_sample).cards}

    in_list: Counter[int] = Counter()
    for card in match.deck_list.cards:
        if not card.is_token:
            in_list[card.base_card_id] += card.copies

    hand: Counter[int] = Counter()
    seen: Counter[int] = Counter()  # copies of my list known to have left the deck
    if match.mulligan is not None:
        kept = [entry.card_id for entry in match.mulligan.opening_hand if entry.kept]
        for card_id in kept + [entry.card_id for entry in match.mulligan.replacements]:
            hand[known[card_id].base_card_id] += 1
            seen[known[card_id].base_card_id] += 1
    played: Counter[int] = Counter()
    drawn_played = 0  # cards of my list I played without knowing they were in my hand: drawn
    effect_draws = 0  # unknown cards my plays' effects drew (card_effects.json)
    banished = False
    over_copies: set[int] = set()  # played more times than my list holds
    by_name = {entry.name: entry.base_card_id for entry in match.deck_list.cards}
    deduced: Counter[tuple[int, int]] = Counter()  # (turn, base): put in my hand by an effect, not yet seen
    names = {card.base_card_id: (card.name, card.cost) for card in known.values()}
    names.update({entry.base_card_id: (entry.name, entry.cost) for entry in match.deck_list.cards})
    types = {card.base_card_id: card.type for card in known.values()}
    types.update({entry.base_card_id: entry.type for entry in match.deck_list.cards})

    def to_hand(base: int, turn_number: int, from_deck: bool) -> None:
        hand[base] += 1
        if from_deck and base in in_list and seen[base] < in_list[base]:  # an effect searched it in the deck (Luis, 2026-12-09)
            seen[base] += 1

    for event in match.events:
        if event.player != "me" or event.card_id not in known:
            continue
        base = known[event.card_id].base_card_id
        if event.kind == "card_added":
            if deduced[(event.turn_number, base)] > 0:  # live saw what an effect already put there
                deduced[(event.turn_number, base)] -= 1
            else:
                to_hand(base, event.turn_number, from_deck=True)
        elif event.kind == "card_play" and event.doubt is None:  # a doubtful one may be a Fusion
            played[base] += 1
            if hand[base] > 0:
                hand[base] -= 1
            elif base in in_list and seen[base] < in_list[base]:
                seen[base] += 1
                drawn_played += 1
            elif base in in_list:
                over_copies.add(base)
            for effect in effects[base].effects if base in effects else ():
                if effect.conditional:
                    continue  # until the effect log shows it happened
                effect_draws += effect.draws
                for search in effect.searches:
                    if search.name in by_name:
                        to_hand(by_name[search.name], event.turn_number, from_deck=True)
                        deduced[(event.turn_number, by_name[search.name])] += 1
                    else:
                        effect_draws += 1  # some card of the deck: which one is not known
                for card_id in effect.generates:
                    if card_id in known:
                        generated = known[card_id].base_card_id
                        to_hand(generated, event.turn_number, from_deck=False)
                        deduced[(event.turn_number, generated)] += 1
                banished = banished or effect.banishes_duplicates

    def entry(base: int, copies: int, shown_cost: int | None = None) -> MyCardOnTurn:
        stats_of = by_base.get(base)
        name, cost = (stats_of.name, stats_of.cost) if stats_of else names[base]
        return _on_turn(base, name, cost if shown_cost is None else shown_cost, copies, stats_of, turn)

    unread: list[int | None] = []
    unknown_override: int | None = None
    if read_hand is not None:
        # The screen shows my hand: what I hold, and so what left my deck, is known.
        groups: Counter[tuple[int, int | None, bool]] = Counter()
        for card in read_hand.cards:
            if card.card_id in known:
                groups[(known[card.card_id].base_card_id, card.cost, card.doubtful)] += 1
            else:
                unread.append(card.cost)
        unread += [None] * max((read_hand.count or 0) - len(read_hand.cards), 0)
        hand = Counter()
        for (base, _, _), copies in groups.items():
            hand[base] += copies
        seen = Counter({base: min(copies, played[base] + hand[base]) for base, copies in in_list.items()})
        unknown_override = len(unread)
        known_hand = [replace(entry(base, copies, cost), doubtful=doubtful) for (base, cost, doubtful), copies in groups.items()]
    else:
        known_hand = [entry(base, copies) for base, copies in hand.items() if copies > 0]
    known_hand.sort(key=lambda card: (card.cost, card.name, card.doubtful))

    pp = max_play_points(turn, "me", match.turn_order)
    playable = [
        entry(base, copies - played[base])
        for base, copies in in_list.items()
        if hand[base] == 0 and copies > played[base] and names[base][1] <= pp
    ]
    playable.sort(key=lambda card: (-(card.adjusted if card.adjusted is not None else -1), card.cost, card.name))
    deck = _deck(match, in_list, seen, drawn_played, effect_draws, banished, over_copies, names, effects, unknown_override)
    left = {card.base_card_id: card for card in deck.cards}
    # Only the cards I may hold: with my whole hand known, or every copy seen, it is none of them.
    playable = [
        replace(card, hand_chance=left[card.base_card_id].hand_chance, draw_chance=left[card.base_card_id].draw_chance)
        for card in playable
        if card.base_card_id in left and (left[card.base_card_id].hand_chance or 0) > 0
    ]
    free = FIELD_PLACES - (len(field.me) if field is not None else 0)
    history = stats.my_turn_plays(Filters(deck_id=match.deck_list.deck_id, turn_order=match.turn_order, mode=match.mode, format=match.format))
    shown = {**names, **{card.base_card_id: (card.name, card.cost) for card in known_hand}}  # a cost reduced in my hand
    held: Counter[int] = Counter()
    for card in known_hand:
        held[card.base_card_id] += card.copies
    plans, source, plans_of = _usual_plans(history, turn, held, left, shown, types, pp, free, lambda base: _edge(entry(base, 1)))
    if not plans:
        plans, source, plans_of = _plans(known_hand, playable, pp, free, types), "cost", 0
    return MyOutlook(
        turn_number=turn,
        phase=phase_of(turn),
        play_points=pp,
        extra_play_point=goes_second("me", match.turn_order),
        mulligan_known=match.mulligan is not None,
        hand=known_hand,
        playable=playable,
        deck=deck,
        plans=plans,
        plans_source=source,
        plans_of=plans_of,
        hand_read=read_hand is not None,
        hand_age_seconds=read_hand.age_seconds if read_hand is not None else None,
        unread=unread,
    )


def _deck(
    match: Match,
    in_list: Counter[int],
    seen: Counter[int],
    drawn_played: int,
    known_effect_draws: int,
    banished: bool,
    over_copies: set[int],
    names: dict[int, tuple[str, int]],
    effects: dict[int, CardEffects],
    unknown_override: int | None = None,
) -> DeckState:
    started = max([turn.number for turn in match.turns if turn.player == "me"], default=0)
    if match.current_turn.player == "me":
        started = max(started, match.current_turn.number)
    draws = max(started - (1 if match.turn_order == "first" else 0), 0)
    total = sum(in_list.values())
    opening_unknown = 0 if match.mulligan is not None else OPENING_HAND
    unknown_in_hand = opening_unknown + draws + known_effect_draws - drawn_played
    effect_draws = known_effect_draws + max(-unknown_in_hand, 0)  # more drawn cards played than draws: effects drew them
    unknown_in_hand = max(unknown_in_hand, 0) if unknown_override is None else unknown_override
    left = {base: copies - seen[base] for base, copies in in_list.items()}  # never below 0: plays are capped
    if banished:  # one copy of each card stays in the deck; the unknown cards in my hand may be second copies
        left = {base: min(copies, 1) for base, copies in left.items()}
    pool = sum(left.values())  # the deck plus the unknown cards in my hand
    in_deck = max(pool - unknown_in_hand, 0)
    cards = [
        DeckCard(
            base_card_id=base,
            name=names[base][0],
            cost=names[base][1],
            copies_left=copies,
            draw_chance=copies / pool if pool > 0 else None,
            hand_chance=_chance_in_hand(pool, copies, unknown_in_hand),
        )
        for base, copies in left.items()
        if copies > 0
    ]
    cards.sort(key=lambda card: (card.cost, card.name))
    without = sorted((base for base in in_list if base not in effects), key=lambda base: (names[base][1], names[base][0]))
    return DeckState(
        total=total,
        draws=draws,
        effect_draws=effect_draws,
        in_deck=in_deck,
        unknown_in_hand=unknown_in_hand,
        over_copies=sorted(names[base][0] for base in over_copies),
        without_effects=[names[base][0] for base in without],
        cards=cards,
    )


def _chance_in_hand(unseen: int, copies: int, unknown: int) -> float | None:
    """At least one of `copies` among `unknown` cards taken from `unseen`, without replacement."""
    if unseen <= 0:
        return None
    unknown = min(unknown, unseen)
    return 1 - math.comb(unseen - copies, unknown) / math.comb(unseen, unknown)


def _on_turn(base: int, name: str, cost: int, copies: int, card: CardStats | None, turn: int) -> MyCardOnTurn:
    """How playing the card on this turn of mine went: on this very turn when I played it
    on it in MIN_TURN_MATCHES matches or more, else in its phase."""
    deck = None if card is None else card.deck
    on_turn = None if card is None else next((each for each in card.by_turn if each.turn_number == turn), None)
    then: Winrate | None
    versus: VersusDeck | None
    if on_turn is not None and on_turn.n >= MIN_TURN_MATCHES:
        scope: CardScope = "turn"
        then, versus = on_turn, on_turn.versus
    else:
        scope = "phase"
        in_phase = None if card is None else next((each for each in card.by_phase if each.phase == phase_of(turn)), None)
        then, versus = in_phase, None if in_phase is None else in_phase.versus
    if then is None or versus is None:
        return MyCardOnTurn(base, name, cost, copies, None, deck, None, "few_data", scope)
    deck_winrate = deck.winrate if deck else None
    lean = leaning(then.n, versus.adjusted, deck_winrate, versus.notable, versus.vs_deck)
    # Like a leaning, a score needs LEAN_MIN_MATCHES: one loss is already points under a good deck.
    score = None
    if versus.adjusted is not None and deck_winrate is not None and then.n >= LEAN_MIN_MATCHES:
        score = round((versus.adjusted - deck_winrate) * 100)
    return MyCardOnTurn(base, name, cost, copies, _plain(then), deck, versus.adjusted, _PLAY[lean], scope, score)


def _edge(card: MyCardOnTurn) -> float:
    if card.adjusted is None or card.deck is None or card.deck.winrate is None:
        return 0.0
    return card.adjusted - card.deck.winrate


def _usual_plans(
    history: list[MyTurnPlays],
    turn: int,
    hand: Counter[int],
    left: dict[int, DeckCard],
    names: dict[int, tuple[str, int]],
    types: dict[int, int],
    pp: int,
    free: int,
    edge_of: Callable[[int], float],
) -> tuple[list[PlayPlan], PlanSource, int]:
    """The cards I played together on this turn of my past matches with this deck, as
    plans: a card I do not know I hold counts with the chance I hold it (the copies taken
    as independent, an approximation), and a plan I cannot hold, play or place is left out."""
    reached = [record for record in history if record.turns_had >= turn]
    if len(reached) >= MIN_TURN_MATCHES:
        source: PlanSource = "turn"
        occurrences = [(record.plays.get(turn, ()), record.won) for record in reached]
    else:  # my turns of the phase I played something on: turns with no play would swamp them
        source = "phase"
        phase = phase_of(turn)
        occurrences = [(cards, record.won) for record in history for number, cards in record.plays.items() if phase_of(number) == phase]
    tally: dict[tuple[int, ...], list[int]] = {}
    for cards, won in occurrences:
        counts = tally.setdefault(cards, [0, 0])
        counts[0] += 1
        counts[1] += won
    plans = []
    for cards, (times, wins) in tally.items():
        if any(base not in names for base in cards):
            continue
        cost = sum(names[base][1] for base in cards)
        if cost > pp or sum(0 if types.get(base) == SPELL else 1 for base in cards) > free:
            continue
        chance = 1.0
        plan_cards = []
        for base, count in sorted(Counter(cards).items(), key=lambda item: (names[item[0]][1], names[item[0]][0])):
            for copy in range(count):
                known = copy < hand[base]
                hand_chance = None if known else (left[base].hand_chance or 0.0) if base in left else 0.0
                chance *= 1.0 if hand_chance is None else hand_chance
                plan_cards.append(PlanCard(base, names[base][0], names[base][1], known, hand_chance))
        if chance <= 0:
            continue
        plans.append(
            PlayPlan(cards=plan_cards, play_points=cost, chance=chance, edge=sum(edge_of(base) for base in cards), times=times, wins=wins)
        )
    plans.sort(key=lambda plan: (plan.chance < 1, -(plan.times or 0), -(plan.wins or 0)))
    return plans[:MAX_USUAL_PLANS], source, len(occurrences)


def _plans(hand: list[MyCardOnTurn], playable: list[MyCardOnTurn], pp: int, free: int, types: dict[int, int]) -> list[PlayPlan]:
    """Every way to play the cards I know I hold within my play points and free places,
    the best kept; then the best that add one card I may hold and spend more."""

    def places(card: MyCardOnTurn) -> int:
        return 0 if types.get(card.base_card_id) == SPELL else 1

    hand = [card for card in hand if card.cost <= pp]
    combos: list[list[MyCardOnTurn]] = []
    for counts in product(*(range(card.copies + 1) for card in hand)):
        cards = [card for card, count in zip(hand, counts) for _ in range(count)]
        if sum(card.cost for card in cards) <= pp and sum(places(card) for card in cards) <= free:
            combos.append(cards)

    def plan(cards: list[MyCardOnTurn], extra: MyCardOnTurn | None) -> PlayPlan:
        every = sorted(cards + ([extra] if extra else []), key=lambda card: (card.cost, card.name))
        return PlayPlan(
            cards=[
                PlanCard(card.base_card_id, card.name, card.cost, known=card is not extra, hand_chance=None if card is not extra else card.hand_chance)
                for card in every
            ],
            play_points=sum(card.cost for card in every),
            chance=1.0 if extra is None else extra.hand_chance or 0.0,
            edge=sum(_edge(card) for card in every),
        )

    def best(plans: list[PlayPlan]) -> PlayPlan | None:
        return max(plans, key=lambda each: (each.play_points, each.edge, -len(each.cards)), default=None)

    known = best([plan(cards, None) for cards in combos if cards])
    spent = known.play_points if known else 0
    likely = []
    for extra in playable:
        if not extra.hand_chance:
            continue
        fitting = [
            plan(cards, extra)
            for cards in combos
            if sum(card.cost for card in cards) + extra.cost <= pp and sum(places(card) for card in cards) + places(extra) <= free
        ]
        candidate = best([each for each in fitting if each.play_points > spent])
        if candidate:
            likely.append(candidate)
    likely.sort(key=lambda each: (-each.play_points, -each.chance, -each.edge))
    return ([known] if known else []) + likely[:MAX_LIKELY_PLANS]


def _plain(group: Winrate) -> Winrate:
    return Winrate(n=group.n, wins=group.wins, winrate=group.winrate, ci_low=group.ci_low, ci_high=group.ci_high, small_sample=group.small_sample)
