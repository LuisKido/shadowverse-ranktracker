"""Matches: the central aggregate. A match is played with one deck list and
records, turn by turn, the cards each player plays."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import Connection, Engine, delete, func, insert, select, update

from ranktracker.catalog import CardCatalog, UnknownCard
from ranktracker.decks import DeckListOfDeck, Decks
from ranktracker.latam import Card
from ranktracker.tables import cards, match_events, matches, mulligan_cards, opponent_tags
from ranktracker.tags import normalize_tag, tag_key

TurnOrder = Literal["first", "second"]
Player = Literal["me", "opponent"]
Result = Literal["win", "loss"]
RecordStatus = Literal["complete", "incomplete", "invalid"]
# For an evolution or super evolution the event's card is the target follower.
EventKind = Literal["card_play", "evolve", "super_evolve"]

OPENING_HAND_SIZE = 4
NEUTRAL_CLASS_ID = 0


class MatchInProgress(Exception):
    """Only one match can be in progress at a time."""


class MatchClosed(Exception):
    """The match is closed: the recording flow cannot change it anymore."""


class OpponentClassRequired(Exception):
    """A match cannot be closed without the opponent's class."""


class InconsistentMulligan(Exception):
    """The mulligan needs 4 opening hand cards and one replacement per returned card."""


class CardNotInDeckList(Exception):
    """A card that has to come from the match's deck list does not."""


class NotFound(Exception):
    """The requested match or deck list does not exist."""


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
    def __init__(self, engine: Engine, decks: Decks, catalog: CardCatalog) -> None:
        self._engine = engine
        self._decks = decks
        self._catalog = catalog

    def start(self, deck_list_id: int, turn_order: TurnOrder, mode: str, format: str) -> Match:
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

    def record_event(self, match_id: int, card_id: int, kind: EventKind = "card_play") -> "RecordedEvent":
        """Records an event of whoever owns the current turn. Game rules (from which
        turn one can evolve, at most 2 per match...) are not checked: cards bend them."""
        card = self._catalog.cards_by_id([card_id]).get(card_id)
        if card is None:
            raise UnknownCard([card_id])
        with self._engine.begin() as connection:
            row = self._in_progress(connection, match_id)
            turn = turn_at(row.turn_order, row.turn_index)
            warnings = self._warnings(row, turn, card)
            connection.execute(
                insert(match_events).values(
                    match_id=match_id,
                    player=turn.player,
                    turn_number=turn.number,
                    kind=kind,
                    card_id=card_id,
                    recorded_at=datetime.now(UTC),
                )
            )
        return RecordedEvent(match=self.get(match_id), warnings=warnings)

    def _warnings(self, match_row, turn: Turn, card: Card) -> list[Warning]:
        """Likely mistakes: my card outside my list, or the opponent's card outside
        their class. Generated cards never warn: any class can create them."""
        if card.is_token:
            return []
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
        """Records the mulligan, replacing any previous one."""
        returned = sum(1 for _, kept in opening_hand if not kept)
        if len(opening_hand) != OPENING_HAND_SIZE or len(replacements) != returned:
            raise InconsistentMulligan()
        with self._engine.begin() as connection:
            row = self._in_progress(connection, match_id)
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

    def update(self, match_id: int, **changes) -> Match:
        """Changes opponent_class_id and/or note, even on a closed match."""
        allowed = {key: value for key, value in changes.items() if key in ("opponent_class_id", "note")}
        with self._engine.begin() as connection:
            self._existing(connection, match_id)
            if allowed:
                connection.execute(update(matches).where(matches.c.id == match_id).values(**allowed))
        return self.get(match_id)

    def close(
        self,
        match_id: int,
        result: Result,
        concession: bool,
        record_status: RecordStatus,
        note: str | None = None,
        opponent_class_id: int | None = None,
    ) -> Match:
        with self._engine.begin() as connection:
            row = self._in_progress(connection, match_id)
            opponent_class_id = opponent_class_id if opponent_class_id is not None else row.opponent_class_id
            if opponent_class_id is None:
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
        return self.get(match_id)

    def defaults(self) -> NewMatchDefaults:
        with self._engine.connect() as connection:
            last_deck_list_id = connection.scalar(
                select(matches.c.deck_list_id).order_by(matches.c.started_at.desc(), matches.c.id.desc()).limit(1)
            )
        return NewMatchDefaults(deck_list_id=last_deck_list_id)

    def current(self) -> Match | None:
        with self._engine.connect() as connection:
            match_id = self._current_id(connection)
        return self.get(match_id) if match_id is not None else None

    def get(self, match_id: int) -> Match:
        with self._engine.connect() as connection:
            row = connection.execute(select(matches).where(matches.c.id == match_id)).one_or_none()
            if row is None:
                raise NotFound(f"match {match_id}")
            events = self._events(connection, match_id)
            mulligan = self._mulligan(connection, match_id)
            tags = connection.scalars(
                select(opponent_tags.c.tag).where(opponent_tags.c.match_id == match_id).order_by(opponent_tags.c.id)
            ).all()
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
        )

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

    def _events(self, connection: Connection, match_id: int) -> list[MatchEvent]:
        rows = connection.execute(
            select(match_events, cards.c.name.label("card_name"), cards.c.is_token)
            .join(cards, cards.c.card_id == match_events.c.card_id)
            .where(match_events.c.match_id == match_id)
            .order_by(match_events.c.id)
        )
        return [
            MatchEvent(
                id=row.id,
                player=row.player,
                turn_number=row.turn_number,
                kind=row.kind,
                card_id=row.card_id,
                card_name=row.card_name,
                is_token=row.is_token,
                recorded_at=row.recorded_at,
            )
            for row in rows
        ]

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
