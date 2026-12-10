"""Matches: the central aggregate. A match is played with one deck list and
records, turn by turn, the cards each player plays."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import Connection, Engine, delete, func, insert, select, update
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from ranktracker.card_effects import CardEffects, Search
from ranktracker.catalog import CardCatalog, UnknownCard
from ranktracker.decks import DeckListOfDeck, Decks
from ranktracker.fusion import FusionState, fusion_doubt
from ranktracker.latam import Card
from ranktracker.play_points import play_doubt
from ranktracker.tables import cards, deck_lists, decks, match_events, match_hands, matches, mulligan_cards, opponent_tags, preferences
from ranktracker.tags import normalize_tag, tag_key

TurnOrder = Literal["first", "second"]
Player = Literal["me", "opponent"]
Result = Literal["win", "loss"]
RecordStatus = Literal["complete", "incomplete", "invalid"]
# For an evolution or super evolution the event's card is the target follower.
EventKind = Literal[
    "card_play", "evolve", "super_evolve", "card_added", "opponent_card_added", "attack", "destroyed", "opponent_destroyed"
]
"""card_added / opponent_card_added: a card reached my hand / the opponent's hand by an
effect, in that turn (whoever's it was).
attack: the card (a follower of the turn's player) attacked other_card_id, or the leader.
destroyed / opponent_destroyed: my / the opponent's follower was destroyed in that turn,
by other_card_id when an attack explains it (ticket 28)."""
ADDED_KINDS = ("card_added", "opponent_card_added")
COMBAT_KINDS = ("attack", "destroyed", "opponent_destroyed")

OPENING_HAND_SIZE = 4
NEUTRAL_CLASS_ID = 0
CHOSEN_DECK_LIST = "chosen_deck_list_id"  # preferences key


class MatchInProgress(Exception):
    """Only one match can be in progress at a time."""


class MatchClosed(Exception):
    """The match is closed: the recording flow cannot change it anymore."""


class OpponentClassRequired(Exception):
    """A match recorded by hand cannot be closed without the opponent's class.
    A detected match can: the detector may not have seen it."""


class ResultRequired(Exception):
    """A match recorded by hand cannot be closed without its result.
    A detected match can: the detector may have missed the result screen."""


class InconsistentMulligan(Exception):
    """The mulligan needs 4 opening hand cards and one replacement per returned card."""


class CardNotInDeckList(Exception):
    """A card that has to come from the match's deck list does not."""


class TurnNotReached(Exception):
    """An event can be recorded in the current turn or an earlier one, never a later one."""


class NotFound(Exception):
    """The requested match, deck list or card does not exist."""


@dataclass(frozen=True)
class Turn:
    player: Player
    number: int  # per player: my 3rd turn is number 3


def turn_at(turn_order: TurnOrder, turn_index: int) -> Turn:
    """The turn after turn_index explicit advances. Players alternate, starting
    with me when I go first and with the opponent when I go second."""
    i_start = turn_order == "first"
    is_mine = (turn_index % 2 == 0) == i_start
    return Turn(player="me" if is_mine else "opponent", number=turn_index // 2 + 1)


def turn_index(turn_order: TurnOrder, turn: Turn) -> int:
    """The inverse of turn_at: how many explicit advances lead to `turn`."""
    starter = "me" if turn_order == "first" else "opponent"
    return (turn.number - 1) * 2 + (0 if turn.player == starter else 1)


@dataclass(frozen=True)
class MatchEvent:
    id: int
    player: Player
    turn_number: int
    kind: str
    card_id: int
    card_name: str
    is_token: bool
    recorded_at: datetime
    doubt: str | None = None
    """Why this card play does not count (it costs more than the player's play points,
    or it may be a Fusion), or None. A doubtful play counts in no statistic."""
    fusion: FusionState | None = None
    """For a card with Fusion that live saw enlarged (ranktracker.fusion)."""
    effects: list[str] = field(default_factory=list)
    """What my play did, deduced from card_effects.json ("robaste 1"): only the effects
    that happen just by playing the card, and only for a play that counts."""
    other_card_id: int | None = None
    other_card_name: str | None = None
    """An attack's target, or the follower that destroyed this one (ticket 28)."""
    at_leader: bool = False
    """An attack on the leader."""


@dataclass(frozen=True)
class MulliganCard:
    card_id: int
    card_name: str
    kept: bool | None = None  # None for replacements


@dataclass(frozen=True)
class Mulligan:
    opening_hand: list[MulliganCard]  # always 4 cards
    replacements: list[MulliganCard]  # one per returned card


@dataclass(frozen=True)
class KeptHandCard:
    card_id: int | None
    """None: live found the card but not which one it is."""
    card_name: str | None
    cost: int | None
    """As shown, maybe reduced; None if not read."""
    doubtful: bool


@dataclass(frozen=True)
class TurnHand:
    """My hand at the start of one of my turns, as live read it (ticket 14 of phase 2)."""

    turn_number: int
    count: int | None
    """What the game's hand counter said: more than the cards are cards not even seen."""
    cards: list[KeptHandCard]


@dataclass(frozen=True)
class Match:
    id: int
    deck_list: DeckListOfDeck
    turn_order: TurnOrder
    mode: str
    format: str
    opponent_class_id: int | None
    current_turn: Turn
    turns: list[Turn]  # every turn so far, in play order; the last one is current_turn
    result: str | None
    concession: bool
    record_status: str | None
    note: str
    started_at: datetime
    closed_at: datetime | None
    events: list[MatchEvent]
    mulligan: Mulligan | None
    opponent_tags: list[str]
    detected: bool  # recorded by the screen detector (Phase 2), not by hand
    hands: list[TurnHand] = field(default_factory=list)  # my hand at the start of my turns, as live read it
    # Both players as the VS screen showed them (ticket 32); None when it was not seen.
    opponent_name: str | None = None
    opponent_points: int | None = None
    my_points: int | None = None


@dataclass(frozen=True)
class MatchSummary:
    """A row of the match history."""

    id: int
    deck_id: int
    deck_name: str
    deck_list_id: int
    turn_order: TurnOrder
    mode: str
    format: str
    opponent_class_id: int | None
    result: str | None
    record_status: str | None
    detected: bool
    started_at: datetime
    closed_at: datetime | None
    turns: int  # turns played so far, both players
    events: int
    # Both players as the VS screen showed them (ticket 32); None when it was not seen.
    opponent_name: str | None = None
    opponent_points: int | None = None
    my_points: int | None = None


@dataclass(frozen=True)
class VersusPlayers:
    """Both players as the VS screen showed them (ticket 32 of phase 2)."""

    opponent_name: str | None = None
    opponent_points: int | None = None
    my_points: int | None = None


def opponent_key(name: str) -> str:
    """An opponent is known by their player name, compared ignoring case and the spaces
    around it: two players with the same name are taken as one (ticket 32)."""
    return name.strip().casefold()


@dataclass(frozen=True)
class NewMatchDefaults:
    deck_list_id: int | None  # the list of the last match
    mode: str = "ranked"
    format: str = "rotation"


@dataclass(frozen=True)
class Warning:
    """Something probably wrong that does not block recording it."""

    code: str
    message: str


@dataclass(frozen=True)
class RecordedEvent:
    match: Match
    warnings: list[Warning]


class Matches:
    def __init__(self, engine: Engine, decks: Decks, catalog: CardCatalog, card_effects: dict[int, CardEffects] | None = None) -> None:
        """card_effects: card_effects.json by base card id, to tell what my plays did."""
        self._engine = engine
        self._decks = decks
        self._catalog = catalog
        self._card_effects = card_effects or {}

    def start(
        self,
        deck_list_id: int,
        turn_order: TurnOrder,
        mode: str,
        format: str,
        detected: bool = False,
        players: VersusPlayers | None = None,
    ) -> Match:
        """players: as the VS screen showed them, when live saw it."""
        players = players or VersusPlayers()
        opponent_name = (players.opponent_name or "").strip() or None
        if self._decks.deck_list(deck_list_id) is None:
            raise NotFound(f"deck list {deck_list_id}")
        with self._engine.begin() as connection:
            if self._current_id(connection) is not None:
                raise MatchInProgress()
            match_id = connection.execute(
                insert(matches).values(
                    deck_list_id=deck_list_id,
                    turn_order=turn_order,
                    mode=mode,
                    format=format,
                    turn_index=0,
                    concession=False,
                    note="",
                    started_at=datetime.now(UTC),
                    detected=detected,
                    opponent_name=opponent_name,
                    opponent_name_key=None if opponent_name is None else opponent_key(opponent_name),
                    opponent_points=players.opponent_points,
                    my_points=players.my_points,
                )
            ).inserted_primary_key[0]
        return self.get(match_id)

    def next_turn(self, match_id: int) -> Match:
        with self._engine.begin() as connection:
            self._in_progress(connection, match_id)
            connection.execute(
                update(matches).where(matches.c.id == match_id).values(turn_index=matches.c.turn_index + 1)
            )
        return self.get(match_id)

    def record_event(
        self,
        match_id: int,
        card_id: int,
        kind: EventKind = "card_play",
        turn: Turn | None = None,
        fusion: FusionState | None = None,
        other_card_id: int | None = None,
        at_leader: bool = False,
    ) -> "RecordedEvent":
        """Records an event in `turn` (by default the current one, of whoever owns it).
        An earlier turn corrects what was missed; a later one is rejected. Game rules
        (from which turn one can evolve, at most 2 per match...) are not checked:
        cards bend them."""
        known = self._catalog.cards_by_id([card_id, *([other_card_id] if other_card_id is not None else [])])
        card = known.get(card_id)
        if card is None or (other_card_id is not None and other_card_id not in known):
            raise UnknownCard([each for each in (card_id, other_card_id) if each is not None and each not in known])
        with self._engine.begin() as connection:
            row = self._in_progress(connection, match_id)
            if turn is None:
                turn = turn_at(row.turn_order, row.turn_index)
            elif turn.number < 1 or turn_index(row.turn_order, turn) > row.turn_index:
                raise TurnNotReached()
            warnings = self._warnings(row, turn, card, kind)
            connection.execute(
                insert(match_events).values(
                    match_id=match_id,
                    player=turn.player,
                    turn_number=turn.number,
                    kind=kind,
                    card_id=card_id,
                    recorded_at=datetime.now(UTC),
                    fusion=fusion,
                    other_card_id=other_card_id,
                    at_leader=at_leader,
                )
            )
        return RecordedEvent(match=self.get(match_id), warnings=warnings)

    def set_fusion(self, event_id: int, fusion: FusionState | None) -> None:
        with self._engine.begin() as connection:
            connection.execute(update(match_events).where(match_events.c.id == event_id).values(fusion=fusion))

    def _warnings(self, match_row, turn: Turn, card: Card, kind: EventKind) -> list[Warning]:
        """Likely mistakes: my card outside my list, or the opponent's card outside
        their class. Generated cards never warn: any class can create them; nor do cards
        added to a hand: effects can put any card there."""
        if kind == "card_play" and (doubt := play_doubt(card.name, card.cost, turn.number, turn.player, match_row.turn_order)):
            return [Warning(code="costs_more_than_play_points", message=doubt)]
        if card.is_token or kind in ADDED_KINDS or kind in COMBAT_KINDS:
            return []  # combat: followers can be stolen or copied
        if turn.player == "me":
            deck_list = self._decks.deck_list(match_row.deck_list_id)
            if any(entry.card_id == card.card_id for entry in deck_list.cards):
                return []
            return [
                Warning(
                    code="card_not_in_deck_list",
                    message=f"{card.name} no está en tu Lista ni es una Carta generada. ¿Te equivocaste de Carta?",
                )
            ]
        opponent_class_id = match_row.opponent_class_id
        if opponent_class_id is None or card.class_id in (opponent_class_id, NEUTRAL_CLASS_ID):
            return []
        return [
            Warning(
                code="card_not_in_opponent_pool",
                message=f"{card.name} no es de la Clase del Rival, ni neutral, ni una Carta generada. ¿Te equivocaste de Carta?",
            )
        ]

    def set_mulligan(self, match_id: int, opening_hand: list[tuple[int, bool]], replacements: list[int]) -> Match:
        """Records the mulligan, replacing any previous one; a closed match too, to
        correct it."""
        returned = sum(1 for _, kept in opening_hand if not kept)
        if len(opening_hand) != OPENING_HAND_SIZE or len(replacements) != returned:
            raise InconsistentMulligan()
        with self._engine.begin() as connection:
            row = self._existing(connection, match_id)
            in_list = {entry.card_id for entry in self._decks.deck_list(row.deck_list_id).cards}
            if any(card_id not in in_list for card_id in [card_id for card_id, _ in opening_hand] + replacements):
                raise CardNotInDeckList()
            connection.execute(delete(mulligan_cards).where(mulligan_cards.c.match_id == match_id))
            rows = [
                {"match_id": match_id, "role": "opening", "position": position, "card_id": card_id, "kept": kept}
                for position, (card_id, kept) in enumerate(opening_hand)
            ] + [
                {"match_id": match_id, "role": "replacement", "position": position, "card_id": card_id, "kept": None}
                for position, card_id in enumerate(replacements)
            ]
            connection.execute(insert(mulligan_cards), rows)
        return self.get(match_id)

    def add_opponent_tag(self, match_id: int, tag: str) -> Match:
        tag = normalize_tag(tag)
        with self._engine.begin() as connection:
            self._existing(connection, match_id)
            key = tag_key(tag)
            already = connection.scalar(
                select(opponent_tags.c.id).where(opponent_tags.c.match_id == match_id, opponent_tags.c.tag_key == key)
            )
            if already is None:
                connection.execute(insert(opponent_tags).values(match_id=match_id, tag=tag, tag_key=key))
        return self.get(match_id)

    def remove_opponent_tag(self, match_id: int, tag: str) -> Match:
        with self._engine.begin() as connection:
            self._existing(connection, match_id)
            connection.execute(
                delete(opponent_tags).where(opponent_tags.c.match_id == match_id, opponent_tags.c.tag_key == tag_key(tag))
            )
        return self.get(match_id)

    def opponent_tag_suggestions(self) -> list[str]:
        """Every opponent tag used so far, once each (as first written), alphabetically."""
        first_use = (
            select(func.min(opponent_tags.c.id).label("id")).group_by(opponent_tags.c.tag_key).subquery()
        )
        with self._engine.connect() as connection:
            rows = connection.execute(
                select(opponent_tags.c.tag)
                .join(first_use, first_use.c.id == opponent_tags.c.id)
                .order_by(opponent_tags.c.tag_key)
            )
            return [row.tag for row in rows]

    def undo_last_event(self, match_id: int) -> Match:
        with self._engine.begin() as connection:
            self._in_progress(connection, match_id)
            last_id = connection.scalar(select(func.max(match_events.c.id)).where(match_events.c.match_id == match_id))
            if last_id is not None:
                connection.execute(delete(match_events).where(match_events.c.id == last_id))
        return self.get(match_id)

    def remove_event(self, match_id: int, event_id: int) -> Match:
        """Removes one event, wherever it is: something that did not happen."""
        with self._engine.begin() as connection:
            self._existing(connection, match_id)
            removed = connection.execute(
                delete(match_events).where(match_events.c.id == event_id, match_events.c.match_id == match_id)
            ).rowcount
            if removed == 0:
                raise NotFound(f"event {event_id} of match {match_id}")
        return self.get(match_id)

    def update(self, match_id: int, **changes) -> Match:
        """Changes opponent_class_id, note and/or deck_list_id (to correct the deck a
        match was recorded with), even on a closed match."""
        allowed = {key: value for key, value in changes.items() if key in ("opponent_class_id", "note", "deck_list_id")}
        with self._engine.begin() as connection:
            self._existing(connection, match_id)
            if "deck_list_id" in allowed and not self._deck_list_exists(connection, allowed["deck_list_id"]):
                raise NotFound(f"deck list {allowed['deck_list_id']}")
            if allowed:
                connection.execute(update(matches).where(matches.c.id == match_id).values(**allowed))
        return self.get(match_id)

    def close(
        self,
        match_id: int,
        result: Result | None,
        concession: bool,
        record_status: RecordStatus,
        note: str | None = None,
        opponent_class_id: int | None = None,
    ) -> Match:
        with self._engine.begin() as connection:
            row = self._in_progress(connection, match_id)
            opponent_class_id = opponent_class_id if opponent_class_id is not None else row.opponent_class_id
            if result is None and not row.detected:
                raise ResultRequired()
            if opponent_class_id is None and not row.detected:
                raise OpponentClassRequired()
            connection.execute(
                update(matches)
                .where(matches.c.id == match_id)
                .values(
                    result=result,
                    concession=concession,
                    record_status=record_status,
                    note=note if note is not None else row.note,
                    opponent_class_id=opponent_class_id,
                    closed_at=datetime.now(UTC),
                )
            )
            connection.execute(  # nobody will watch the field for them any more
                update(match_events)
                .where(match_events.c.match_id == match_id, match_events.c.fusion == "pending")
                .values(fusion="unconfirmed")
            )
        return self.get(match_id)

    def record_against(self, opponent_name: str, before_match_id: int) -> tuple[int, int]:
        """(wins, losses) in my closed matches against the player `opponent_name` before
        `before_match_id` (ticket 32); matches with errors (invalid) do not count."""
        query = (
            select(matches.c.result, func.count())
            .where(
                matches.c.opponent_name_key == opponent_key(opponent_name),
                matches.c.id != before_match_id,
                matches.c.result.is_not(None),
                matches.c.record_status.is_distinct_from("invalid"),
            )
            .group_by(matches.c.result)
        )
        with self._engine.connect() as connection:
            counts = dict(connection.execute(query).all())
        return counts.get("win", 0), counts.get("loss", 0)

    def history(self) -> list[MatchSummary]:
        """Every match, newest first."""
        events = (
            select(match_events.c.match_id, func.count().label("events"))
            .group_by(match_events.c.match_id)
            .subquery()
        )
        query = (
            select(
                matches,
                decks.c.id.label("deck_id"),
                decks.c.name.label("deck_name"),
                func.coalesce(events.c.events, 0).label("events"),
            )
            .join(deck_lists, deck_lists.c.id == matches.c.deck_list_id)
            .join(decks, decks.c.id == deck_lists.c.deck_id)
            .outerjoin(events, events.c.match_id == matches.c.id)
            .order_by(matches.c.started_at.desc(), matches.c.id.desc())
        )
        with self._engine.connect() as connection:
            rows = connection.execute(query).all()
        return [
            MatchSummary(
                id=row.id,
                deck_id=row.deck_id,
                deck_name=row.deck_name,
                deck_list_id=row.deck_list_id,
                turn_order=row.turn_order,
                mode=row.mode,
                format=row.format,
                opponent_class_id=row.opponent_class_id,
                result=row.result,
                record_status=row.record_status,
                detected=row.detected,
                started_at=row.started_at,
                closed_at=row.closed_at,
                turns=row.turn_index + 1,
                events=row.events,
                opponent_name=row.opponent_name,
                opponent_points=row.opponent_points,
                my_points=row.my_points,
            )
            for row in rows
        ]

    def delete(self, match_id: int) -> None:
        """Deletes the match with its events, mulligan, opponent tags and hands."""
        with self._engine.begin() as connection:
            self._existing(connection, match_id)
            for child in (match_events, mulligan_cards, opponent_tags, match_hands):
                connection.execute(delete(child).where(child.c.match_id == match_id))
            connection.execute(delete(matches).where(matches.c.id == match_id))

    def defaults(self) -> NewMatchDefaults:
        """New matches use the list chosen last (in the app, or by importing a deck), or
        else the list of the last match."""
        with self._engine.connect() as connection:
            chosen = connection.scalar(select(preferences.c.value).where(preferences.c.key == CHOSEN_DECK_LIST))
            if chosen is not None and self._deck_list_exists(connection, int(chosen)):
                return NewMatchDefaults(deck_list_id=int(chosen))
            last_deck_list_id = connection.scalar(
                select(matches.c.deck_list_id).order_by(matches.c.started_at.desc(), matches.c.id.desc()).limit(1)
            )
        return NewMatchDefaults(deck_list_id=last_deck_list_id)

    def choose_deck_list(self, deck_list_id: int) -> NewMatchDefaults:
        """The list new matches use from now on (the detector included)."""
        with self._engine.begin() as connection:
            if not self._deck_list_exists(connection, deck_list_id):
                raise NotFound(f"deck list {deck_list_id}")
            row = {"key": CHOSEN_DECK_LIST, "value": str(deck_list_id)}
            connection.execute(sqlite_insert(preferences).values(**row).on_conflict_do_update(index_elements=["key"], set_=row))
        return self.defaults()

    @staticmethod
    def _deck_list_exists(connection: Connection, deck_list_id: int) -> bool:
        return connection.scalar(select(deck_lists.c.id).where(deck_lists.c.id == deck_list_id)) is not None

    def current(self) -> Match | None:
        with self._engine.connect() as connection:
            match_id = self._current_id(connection)
        return self.get(match_id) if match_id is not None else None

    def get(self, match_id: int) -> Match:
        with self._engine.connect() as connection:
            row = connection.execute(select(matches).where(matches.c.id == match_id)).one_or_none()
            if row is None:
                raise NotFound(f"match {match_id}")
            events = self._events(connection, match_id, row.turn_order)
            mulligan = self._mulligan(connection, match_id)
            tags = connection.scalars(
                select(opponent_tags.c.tag).where(opponent_tags.c.match_id == match_id).order_by(opponent_tags.c.id)
            ).all()
            hands = self._hands(connection, match_id)
        return Match(
            id=row.id,
            deck_list=self._decks.deck_list(row.deck_list_id),
            turn_order=row.turn_order,
            mode=row.mode,
            format=row.format,
            opponent_class_id=row.opponent_class_id,
            current_turn=turn_at(row.turn_order, row.turn_index),
            turns=[turn_at(row.turn_order, index) for index in range(row.turn_index + 1)],
            result=row.result,
            concession=row.concession,
            record_status=row.record_status,
            note=row.note,
            started_at=row.started_at,
            closed_at=row.closed_at,
            events=events,
            mulligan=mulligan,
            opponent_tags=list(tags),
            detected=row.detected,
            hands=hands,
            opponent_name=row.opponent_name,
            opponent_points=row.opponent_points,
            my_points=row.my_points,
        )

    def keep_hand(self, cards: list[tuple[int | None, int | None, bool]], count: int | None) -> None:
        """Keeps my hand as live read it, (card_id, cost, doubtful) left to right, as the
        hand at the start of my turn in progress: the fullest one read before my first
        play of the turn (the card drawn may not have reached my hand yet; one with fewer
        cards is one being played). Outside my turn, or without a match, nothing."""
        size = count if count is not None else len(cards)
        with self._engine.begin() as connection:
            match_id = self._current_id(connection)
            if match_id is None:
                return
            row = self._existing(connection, match_id)
            turn = turn_at(row.turn_order, row.turn_index)
            if turn.player != "me":
                return
            played = connection.scalar(
                select(func.count())
                .select_from(match_events)
                .where(
                    match_events.c.match_id == match_id,
                    match_events.c.player == "me",
                    match_events.c.kind == "card_play",
                    match_events.c.turn_number == turn.number,
                )
            )
            if played:
                return
            kept = connection.execute(
                select(match_hands).where(match_hands.c.match_id == match_id, match_hands.c.turn_number == turn.number)
            ).one_or_none()
            if kept is not None and (kept.count if kept.count is not None else len(kept.cards)) > size:
                return
            values = {
                "count": count,
                "cards": [{"card_id": card_id, "cost": cost, "doubtful": doubtful} for card_id, cost, doubtful in cards],
            }
            if kept is None:
                connection.execute(insert(match_hands).values(match_id=match_id, turn_number=turn.number, **values))
            else:
                connection.execute(update(match_hands).where(match_hands.c.id == kept.id).values(**values))

    def _hands(self, connection: Connection, match_id: int) -> list[TurnHand]:
        rows = connection.execute(
            select(match_hands).where(match_hands.c.match_id == match_id).order_by(match_hands.c.turn_number)
        ).all()
        card_ids = {card["card_id"] for row in rows for card in row.cards if card["card_id"] is not None}
        names = dict(connection.execute(select(cards.c.card_id, cards.c.name).where(cards.c.card_id.in_(card_ids))).all())
        return [
            TurnHand(
                turn_number=row.turn_number,
                count=row.count,
                cards=[
                    KeptHandCard(
                        card_id=card["card_id"] if card["card_id"] in names else None,
                        card_name=names.get(card["card_id"]),
                        cost=card["cost"],
                        doubtful=card["doubtful"] and card["card_id"] in names,
                    )
                    for card in row.cards
                ],
            )
            for row in rows
        ]

    def _existing(self, connection: Connection, match_id: int):
        row = connection.execute(select(matches).where(matches.c.id == match_id)).one_or_none()
        if row is None:
            raise NotFound(f"match {match_id}")
        return row

    def _in_progress(self, connection: Connection, match_id: int):
        row = self._existing(connection, match_id)
        if row.closed_at is not None:
            raise MatchClosed()
        return row

    def _current_id(self, connection: Connection) -> int | None:
        return connection.scalar(select(matches.c.id).where(matches.c.closed_at.is_(None)))

    def _events(self, connection: Connection, match_id: int, turn_order: TurnOrder) -> list[MatchEvent]:
        other = cards.alias("other")
        rows = connection.execute(
            select(
                match_events,
                cards.c.name.label("card_name"),
                cards.c.is_token,
                cards.c.cost,
                cards.c.base_card_id,
                other.c.name.label("other_card_name"),
            )
            .join(cards, cards.c.card_id == match_events.c.card_id)
            .outerjoin(other, other.c.card_id == match_events.c.other_card_id)
            .where(match_events.c.match_id == match_id)
            .order_by(match_events.c.id)
        ).all()
        generated = {card_id for row in rows for effect in self._effects_of(row) for card_id in effect.generates}
        generated_names = dict(connection.execute(select(cards.c.card_id, cards.c.name).where(cards.c.card_id.in_(generated))).all())
        events = []
        for row in rows:
            doubt = (
                (fusion_doubt(row.card_name, row.fusion) or play_doubt(row.card_name, row.cost, row.turn_number, row.player, turn_order))
                if row.kind == "card_play"
                else None
            )
            events.append(
                MatchEvent(
                    id=row.id,
                    player=row.player,
                    turn_number=row.turn_number,
                    kind=row.kind,
                    card_id=row.card_id,
                    card_name=row.card_name,
                    is_token=row.is_token,
                    recorded_at=row.recorded_at,
                    doubt=doubt,
                    fusion=row.fusion,
                    effects=[] if doubt else [text for effect in self._effects_of(row) for text in _deduced(effect, generated_names)],
                    other_card_id=row.other_card_id,
                    other_card_name=row.other_card_name,
                    at_leader=row.at_leader,
                )
            )
        return events

    def _effects_of(self, row):
        """The effects of my card play that happen just by playing it (card_effects.json)."""
        if row.player != "me" or row.kind != "card_play" or row.base_card_id not in self._card_effects:
            return []
        return [effect for effect in self._card_effects[row.base_card_id].effects if not effect.conditional]

    def _mulligan(self, connection: Connection, match_id: int) -> Mulligan | None:
        rows = connection.execute(
            select(mulligan_cards, cards.c.name.label("card_name"))
            .join(cards, cards.c.card_id == mulligan_cards.c.card_id)
            .where(mulligan_cards.c.match_id == match_id)
            .order_by(mulligan_cards.c.role, mulligan_cards.c.position)
        ).all()
        if not rows:
            return None
        return Mulligan(
            opening_hand=[
                MulliganCard(card_id=row.card_id, card_name=row.card_name, kept=row.kept)
                for row in rows
                if row.role == "opening"
            ],
            replacements=[
                MulliganCard(card_id=row.card_id, card_name=row.card_name) for row in rows if row.role == "replacement"
            ],
        )


_SEARCH_TYPE = {"follower": "un Seguidor", "amulet": "un Amuleto", "spell": "un Hechizo"}


def _deduced(effect, generated_names: dict[int, str]) -> list[str]:
    """What an effect did, for the record ("robaste 2", "a tu mano: Collar Dorado")."""
    texts = []
    if effect.draws:
        texts.append(f"robaste {effect.draws}")
    texts += [f"buscaste {_searched(search)}" for search in effect.searches]
    if effect.generates:
        texts.append("a tu mano: " + ", ".join(generated_names.get(card_id, str(card_id)) for card_id in effect.generates))
    if effect.banishes_duplicates:
        texts.append("desterraste los duplicados de tu Mazo")
    return texts


def _searched(search: Search) -> str:
    if search.name:
        return search.name
    what = _SEARCH_TYPE.get(search.type or "", "una Carta")
    return f"{what} de coste {search.cost}" if search.cost is not None else what
