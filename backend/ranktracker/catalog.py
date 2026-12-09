"""CardCatalog: the local copy of the LatAm cards (ADR 0002)."""

import unicodedata
from collections.abc import Collection
from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime

from sqlalchemy import Engine, func, insert, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from ranktracker.latam import Card, LatamSource
from ranktracker.tables import cards, catalog_syncs


def normalize_for_search(text: str) -> str:
    """Casefold and strip accents, so "angel" matches "Ángel"."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).casefold()


class UnknownCard(Exception):
    """Some card IDs are not in the local catalog."""

    def __init__(self, card_ids: Collection[int]) -> None:
        super().__init__(f"unknown card ids: {sorted(card_ids)}")
        self.card_ids = sorted(card_ids)


@dataclass(frozen=True)
class CatalogSummary:
    card_count: int
    last_synced_at: datetime | None


class CardCatalog:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def summary(self) -> CatalogSummary:
        with self._engine.connect() as connection:
            card_count = connection.scalar(select(func.count()).select_from(cards))
            last_synced_at = connection.scalar(select(func.max(catalog_syncs.c.synced_at)))
        return CatalogSummary(card_count=card_count, last_synced_at=last_synced_at)

    def sync(self, source: LatamSource) -> CatalogSummary:
        fetched = source.fetch_cards()
        with self._engine.begin() as connection:
            for card in fetched:
                row = asdict(card) | {"search_name": normalize_for_search(card.name)}
                upsert = sqlite_insert(cards).values(**row)
                connection.execute(upsert.on_conflict_do_update(index_elements=["card_id"], set_=row))
            connection.execute(insert(catalog_syncs).values(synced_at=datetime.now(UTC)))
        return self.summary()

    def search(
        self,
        text: str = "",
        class_ids: Collection[int] = (),
        is_token: bool | None = None,
    ) -> list[Card]:
        """Cards whose name contains every word of text; class 0 is neutral."""
        query = select(*(cards.c[field.name] for field in fields(Card))).order_by(cards.c.cost, cards.c.name)
        for word in normalize_for_search(text).split():
            query = query.where(cards.c.search_name.contains(word, autoescape=True))
        if class_ids:
            query = query.where(cards.c.class_id.in_(class_ids))
        if is_token is not None:
            query = query.where(cards.c.is_token == is_token)
        with self._engine.connect() as connection:
            return [_card(row) for row in connection.execute(query)]

    def cards_by_id(self, card_ids: Collection[int]) -> dict[int, Card]:
        query = select(*(cards.c[field.name] for field in fields(Card))).where(cards.c.card_id.in_(card_ids))
        with self._engine.connect() as connection:
            return {row.card_id: _card(row) for row in connection.execute(query)}


def _card(row) -> Card:
    values = dict(row._mapping)
    return Card(**values | {"related_card_ids": tuple(values["related_card_ids"] or ())})
