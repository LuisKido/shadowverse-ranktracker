"""Decks: a deck idea (name, class) and its exact 40-card lists over time."""

from collections.abc import Collection
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from sqlalchemy import Connection, Engine, delete, func, insert, select

from ranktracker.catalog import CardCatalog, UnknownCard
from ranktracker.latam import Card, InvalidDeckLink, LatamSource, extract_deck_hash
from ranktracker.tables import (
    cards,
    deck_list_cards,
    deck_lists,
    decks,
    match_events,
    matches,
    mulligan_cards,
    opponent_tags,
)

DECK_SIZE = 40


class DeckNotFound(Exception):
    pass


class DeckInUse(Exception):
    """A deck cannot be deleted while a match in progress uses one of its lists."""


@dataclass(frozen=True)
class DeckListEntry:
    card_id: int
    base_card_id: int
    name: str
    cost: int
    class_id: int
    type: int
    is_token: bool
    copies: int

    @classmethod
    def of(cls, card: Card, copies: int) -> "DeckListEntry":
        fields = asdict(card)
        return cls(**{name: fields[name] for name in cls.__dataclass_fields__ if name != "copies"}, copies=copies)


def _sorted_entries(entries) -> list[DeckListEntry]:
    return sorted(entries, key=lambda entry: (entry.cost, entry.name))


@dataclass(frozen=True)
class DeckListPreview:
    deck_hash: str
    class_id: int
    battle_format: int
    cards: list[DeckListEntry]


@dataclass(frozen=True)
class DeckList:
    id: int
    deck_hash: str
    battle_format: int
    created_at: datetime
    cards: list[DeckListEntry]


@dataclass(frozen=True)
class DeckListOfDeck(DeckList):
    """A deck list together with the deck it belongs to."""

    deck_id: int
    deck_name: str
    class_id: int


@dataclass(frozen=True)
class Deck:
    id: int
    name: str
    class_id: int
    current_list: DeckList
    match_count: int  # matches played with any of its lists


class Decks:
    def __init__(self, engine: Engine, catalog: CardCatalog, source: LatamSource) -> None:
        self._engine = engine
        self._catalog = catalog
        self._source = source

    def preview(self, link: str) -> DeckListPreview:
        deck_hash = extract_deck_hash(link)
        deck = self._source.decode_deck(deck_hash)
        if sum(deck.copies.values()) != DECK_SIZE:
            raise InvalidDeckLink(link)
        known = self._known_cards(deck.copies)
        return DeckListPreview(
            deck_hash=deck_hash,
            class_id=deck.class_id,
            battle_format=deck.battle_format,
            cards=_sorted_entries(DeckListEntry.of(known[card_id], copies) for card_id, copies in deck.copies.items()),
        )

    def create(self, name: str, link: str) -> Deck:
        """A new deck whose first list is the one behind link."""
        preview = self.preview(link)
        now = datetime.now(UTC)
        with self._engine.begin() as connection:
            deck_id = connection.execute(
                insert(decks).values(name=name, class_id=preview.class_id, created_at=now)
            ).inserted_primary_key[0]
            deck_list_id = connection.execute(
                insert(deck_lists).values(
                    deck_id=deck_id,
                    deck_hash=preview.deck_hash,
                    battle_format=preview.battle_format,
                    created_at=now,
                )
            ).inserted_primary_key[0]
            connection.execute(
                insert(deck_list_cards),
                [
                    {"deck_list_id": deck_list_id, "card_id": entry.card_id, "copies": entry.copies}
                    for entry in preview.cards
                ],
            )
        return self.get(deck_id)

    def get(self, deck_id: int) -> Deck:
        with self._engine.connect() as connection:
            row = connection.execute(select(decks).where(decks.c.id == deck_id)).one()
            return self._deck(connection, row)

    def deck_list(self, deck_list_id: int) -> DeckListOfDeck | None:
        with self._engine.connect() as connection:
            row = connection.execute(
                select(deck_lists, decks.c.name.label("deck_name"), decks.c.class_id)
                .join(decks, decks.c.id == deck_lists.c.deck_id)
                .where(deck_lists.c.id == deck_list_id)
            ).one_or_none()
            if row is None:
                return None
            deck_list = self._deck_list(connection, row)
        return DeckListOfDeck(**asdict(deck_list) | {"cards": deck_list.cards}, deck_id=row.deck_id, deck_name=row.deck_name, class_id=row.class_id)

    def list(self) -> list[Deck]:
        with self._engine.connect() as connection:
            rows = connection.execute(select(decks).order_by(decks.c.name)).all()
            return [self._deck(connection, row) for row in rows]

    def delete(self, deck_id: int) -> None:
        """Deletes the deck, its lists and every match played with them."""
        with self._engine.begin() as connection:
            if connection.scalar(select(decks.c.id).where(decks.c.id == deck_id)) is None:
                raise DeckNotFound(deck_id)
            list_ids = select(deck_lists.c.id).where(deck_lists.c.deck_id == deck_id)
            match_ids = select(matches.c.id).where(matches.c.deck_list_id.in_(list_ids))
            if connection.scalar(match_ids.where(matches.c.closed_at.is_(None)).limit(1)) is not None:
                raise DeckInUse(deck_id)
            for child in (match_events, mulligan_cards, opponent_tags):
                connection.execute(delete(child).where(child.c.match_id.in_(match_ids)))
            connection.execute(delete(matches).where(matches.c.deck_list_id.in_(list_ids)))
            connection.execute(delete(deck_list_cards).where(deck_list_cards.c.deck_list_id.in_(list_ids)))
            connection.execute(delete(deck_lists).where(deck_lists.c.deck_id == deck_id))
            connection.execute(delete(decks).where(decks.c.id == deck_id))

    def _deck(self, connection: Connection, row) -> Deck:
        current = connection.execute(
            select(deck_lists).where(deck_lists.c.deck_id == row.id).order_by(deck_lists.c.id.desc()).limit(1)
        ).one()
        match_count = connection.scalar(
            select(func.count())
            .select_from(matches.join(deck_lists, deck_lists.c.id == matches.c.deck_list_id))
            .where(deck_lists.c.deck_id == row.id)
        )
        return Deck(
            id=row.id,
            name=row.name,
            class_id=row.class_id,
            current_list=self._deck_list(connection, current),
            match_count=match_count,
        )

    def _deck_list(self, connection: Connection, row) -> DeckList:
        entry_columns = [cards.c[name] for name in DeckListEntry.__dataclass_fields__ if name != "copies"]
        entries = connection.execute(
            select(*entry_columns, deck_list_cards.c.copies)
            .join(cards, cards.c.card_id == deck_list_cards.c.card_id)
            .where(deck_list_cards.c.deck_list_id == row.id)
        )
        return DeckList(
            id=row.id,
            deck_hash=row.deck_hash,
            battle_format=row.battle_format,
            created_at=row.created_at,
            cards=_sorted_entries(DeckListEntry(**entry._mapping) for entry in entries),
        )

    def _known_cards(self, card_ids: Collection[int]) -> dict[int, Card]:
        """Catalog cards for card_ids, syncing once if some are missing (e.g. a new set)."""
        known = self._catalog.cards_by_id(card_ids)
        if len(known) < len(card_ids):
            self._catalog.sync(self._source)
            known = self._catalog.cards_by_id(card_ids)
        missing = set(card_ids) - known.keys()
        if missing:
            raise UnknownCard(missing)
        return known
