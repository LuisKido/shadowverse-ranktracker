"""The live board of the match in progress (ticket 12 of phase 2): what a coach would
look at during the match. The field as `live` reads it, what this opponent tends to play
on their next turn, and my cards that go with winning on my turn.

The field lives in memory, like the live mulligan: it only matters while the match is
being played."""

import time
from collections.abc import Callable
from dataclasses import dataclass

from collections import Counter
from typing import Literal

from ranktracker.card_effects import CardEffects
from ranktracker.catalog import Card
from ranktracker.live_mulligan import Leaning, leaning
from ranktracker.matches import Match
from ranktracker.play_points import goes_second, max_play_points
from ranktracker.stats import DEFAULT_SMALL_SAMPLE, CardStats, Filters, Stats, VersusDeck, Winrate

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
class OpponentPlay:
    base_card_id: int
    name: str
    cost: int
    seen_on_turn: int
    """Matches against the class where they played it on this turn."""
    share: float
    """Of my matches against the class (and tag)."""
    winrate: Winrate
    """Mine, in the matches where they played it on this turn."""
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
    matches: Winrate
    """My matches against the class (and tag): what the shares are of."""
    plays: list[OpponentPlay]
    """Most frequent on that turn first."""


Play = Literal["play", "hold", "lean_play", "lean_hold", "no_difference", "few_data"]
_PLAY: dict[Leaning, Play] = {
    "above": "play",
    "below": "hold",
    "lean_above": "lean_play",
    "lean_below": "lean_hold",
    "even": "no_difference",
    "few_data": "few_data",
}


@dataclass(frozen=True)
class MyCardOnTurn:
    base_card_id: int
    name: str
    cost: int
    copies: int
    """In the hand (known hand), or left in the deck (cards I may have drawn)."""
    on_turn: Winrate | None
    """Mine, in the matches where I played it on this turn; None if never."""
    deck: Winrate | None
    """Mine, in the matches of decks that carry it."""
    adjusted: float | None
    suggestion: Play
    """Play it or hold it this turn, from how playing it on this turn went."""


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


@dataclass(frozen=True)
class MyOutlook:
    turn_number: int
    """My turn being played, or my next one."""
    play_points: int
    """The most I can spend on it, the extra one included."""
    extra_play_point: bool
    """Whether play_points counts the extra one of the player going second."""
    mulligan_known: bool
    """Whether the match has its mulligan: without it, the known hand is only the cards added."""
    hand: list[MyCardOnTurn]
    """What I know I hold: the hand after the mulligan, plus the cards added to my hand,
    minus the cards I played. Ordinary draws are not detected yet."""
    playable: list[MyCardOnTurn]
    """The rest of my list I can pay this turn: cards I may have drawn. Best first."""
    deck: DeckState


@dataclass(frozen=True)
class LiveBoard:
    match_id: int
    field: BoardField | None
    opponent: OpponentOutlook
    mine: MyOutlook


def build_board(
    match: Match,
    field: BoardField | None,
    stats: Stats,
    known: dict[int, Card],
    small_sample: int = DEFAULT_SMALL_SAMPLE,
    effects: dict[int, CardEffects] | None = None,
) -> LiveBoard:
    """known: the catalog cards of the match's events and mulligan, and of the cards their
    effects generate, by card id. effects: card_effects.json, by base card id."""
    base_of = {card_id: card.base_card_id for card_id, card in known.items()}
    return LiveBoard(
        match_id=match.id,
        field=field,
        opponent=_opponent(match, stats, base_of, small_sample),
        mine=_mine(match, stats, known, small_sample, effects or {}),
    )


def _turn_of(match: Match, player: str) -> int:
    """`player`'s turn being played, or their next one."""
    played = sum(1 for turn in match.turns if turn.player == player)
    return match.current_turn.number if match.current_turn.player == player else played + 1


def _opponent(match: Match, stats: Stats, base_of: dict[int, int], small_sample: int) -> OpponentOutlook:
    turn = _turn_of(match, "opponent")
    class_id = match.opponent_class_id
    empty = Winrate(n=0, wins=0, winrate=None, ci_low=None, ci_high=None, small_sample=True)
    if class_id is None:
        return OpponentOutlook(opponent_class_id=None, tag=None, turn_number=turn, matches=empty, plays=[])
    tag = match.opponent_tags[0] if match.opponent_tags else None
    filters = Filters(opponent_class_id=class_id, mode=match.mode, format=match.format, opponent_tag=tag)
    entry = next((entry for entry in stats.opponent_cards(filters, small_sample).classes if entry.opponent_class_id == class_id), None)
    if entry is None:
        return OpponentOutlook(opponent_class_id=class_id, tag=tag, turn_number=turn, matches=empty, plays=[])
    played = {
        base_of.get(event.card_id)
        for event in match.events
        if event.player == "opponent" and event.kind == "card_play" and event.doubt is None
    }
    plays = []
    for card in entry.cards:
        on_turn = next((each for each in card.by_turn if each.turn_number == turn), None)
        if on_turn is None:
            continue
        plays.append(
            OpponentPlay(
                base_card_id=card.base_card_id,
                name=card.name,
                cost=card.cost,
                seen_on_turn=on_turn.n,
                share=on_turn.n / entry.matches.n,
                winrate=_plain(on_turn),
                versus=on_turn.versus,
                played_this_match=card.base_card_id in played,
            )
        )
    plays.sort(key=lambda play: (-play.seen_on_turn, play.cost, play.name))
    return OpponentOutlook(
        opponent_class_id=class_id, tag=tag, turn_number=turn, matches=entry.matches, plays=plays[:MAX_OPPONENT_PLAYS]
    )


def _mine(match: Match, stats: Stats, known: dict[int, Card], small_sample: int, effects: dict[int, CardEffects]) -> MyOutlook:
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

    def entry(base: int, copies: int) -> MyCardOnTurn:
        stats_of = by_base.get(base)
        name, cost = (stats_of.name, stats_of.cost) if stats_of else names[base]
        return _on_turn(base, name, cost, copies, stats_of, turn)

    known_hand = [entry(base, copies) for base, copies in hand.items() if copies > 0]
    known_hand.sort(key=lambda card: (card.cost, card.name))

    pp = max_play_points(turn, "me", match.turn_order)
    playable = [
        entry(base, copies - played[base])
        for base, copies in in_list.items()
        if hand[base] == 0 and copies > played[base] and names[base][1] <= pp
    ]
    playable.sort(key=lambda card: (-(card.adjusted if card.adjusted is not None else -1), card.cost, card.name))
    return MyOutlook(
        turn_number=turn,
        play_points=pp,
        extra_play_point=goes_second("me", match.turn_order),
        mulligan_known=match.mulligan is not None,
        hand=known_hand,
        playable=playable,
        deck=_deck(match, in_list, seen, drawn_played, effect_draws, banished, over_copies, names, effects),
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
) -> DeckState:
    started = max([turn.number for turn in match.turns if turn.player == "me"], default=0)
    if match.current_turn.player == "me":
        started = max(started, match.current_turn.number)
    draws = max(started - (1 if match.turn_order == "first" else 0), 0)
    total = sum(in_list.values())
    opening_unknown = 0 if match.mulligan is not None else OPENING_HAND
    unknown_in_hand = opening_unknown + draws + known_effect_draws - drawn_played
    effect_draws = known_effect_draws + max(-unknown_in_hand, 0)  # more drawn cards played than draws: effects drew them
    unknown_in_hand = max(unknown_in_hand, 0)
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


def _on_turn(base: int, name: str, cost: int, copies: int, card: CardStats | None, turn: int) -> MyCardOnTurn:
    on_turn = None if card is None else next((each for each in card.by_turn if each.turn_number == turn), None)
    deck = None if card is None else card.deck
    if on_turn is None or on_turn.versus is None:
        return MyCardOnTurn(base, name, cost, copies, None, deck, None, "few_data")
    versus = on_turn.versus
    lean = leaning(on_turn.n, versus.adjusted, deck.winrate if deck else None, versus.notable, versus.vs_deck)
    return MyCardOnTurn(base, name, cost, copies, _plain(on_turn), deck, versus.adjusted, _PLAY[lean])


def _plain(group: Winrate) -> Winrate:
    return Winrate(n=group.n, wins=group.wins, winrate=group.winrate, ci_low=group.ci_low, ci_high=group.ci_high, small_sample=group.small_sample)
