"""SQLAlchemy Core tables. Schema changes go through Alembic migrations."""

from datetime import UTC, datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, MetaData, String, Table, UniqueConstraint
from sqlalchemy.types import TypeDecorator


class UtcDateTime(TypeDecorator):
    """Stores datetimes as naive UTC (SQLite has no timezones) and reads them back as aware UTC."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("UtcDateTime needs a timezone-aware datetime")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        return value.replace(tzinfo=UTC) if value is not None else None


metadata = MetaData()

cards = Table(
    "cards",
    metadata,
    Column("card_id", Integer, primary_key=True),
    Column("base_card_id", Integer, nullable=False, index=True),
    Column("name", String, nullable=False),
    Column("search_name", String, nullable=False),  # casefolded, accents stripped
    Column("cost", Integer, nullable=False),
    Column("atk", Integer, nullable=False),
    Column("life", Integer, nullable=False),
    Column("class_id", Integer, nullable=False),
    Column("type", Integer, nullable=False),
    Column("card_set_id", Integer, nullable=False),
    Column("rarity", Integer, nullable=False),
    Column("is_token", Boolean, nullable=False),
    Column("is_include_rotation", Boolean, nullable=False),
    Column("card_image_hash", String, nullable=False),
)

catalog_syncs = Table(
    "catalog_syncs",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("synced_at", UtcDateTime, nullable=False),
)

decks = Table(
    "decks",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String, nullable=False),
    Column("class_id", Integer, nullable=False),
    Column("created_at", UtcDateTime, nullable=False),
)

deck_lists = Table(
    "deck_lists",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("deck_id", Integer, ForeignKey("decks.id"), nullable=False, index=True),
    Column("deck_hash", String, nullable=False),
    Column("battle_format", Integer, nullable=False),
    Column("created_at", UtcDateTime, nullable=False),
)

deck_list_cards = Table(
    "deck_list_cards",
    metadata,
    Column("deck_list_id", Integer, ForeignKey("deck_lists.id"), primary_key=True),
    Column("card_id", Integer, ForeignKey("cards.card_id"), primary_key=True),
    Column("copies", Integer, nullable=False),
)

matches = Table(
    "matches",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("deck_list_id", Integer, ForeignKey("deck_lists.id"), nullable=False, index=True),
    Column("turn_order", String, nullable=False),  # "first" | "second"
    Column("mode", String, nullable=False),
    Column("format", String, nullable=False),
    Column("opponent_class_id", Integer, nullable=True),
    Column("turn_index", Integer, nullable=False),  # explicit turn advances since the first turn
    Column("result", String, nullable=True),  # "win" | "loss"
    Column("concession", Boolean, nullable=False),
    Column("record_status", String, nullable=True),  # "complete" | "incomplete" | "invalid"
    Column("note", String, nullable=False),
    Column("started_at", UtcDateTime, nullable=False),
    Column("closed_at", UtcDateTime, nullable=True),
)

match_events = Table(
    "match_events",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("match_id", Integer, ForeignKey("matches.id"), nullable=False, index=True),
    Column("player", String, nullable=False),  # "me" | "opponent"
    Column("turn_number", Integer, nullable=False),  # per player
    Column("kind", String, nullable=False),  # "card_play" | "evolve" | "super_evolve"
    Column("card_id", Integer, ForeignKey("cards.card_id"), nullable=False),
    Column("recorded_at", UtcDateTime, nullable=False),
)

mulligan_cards = Table(
    "mulligan_cards",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("match_id", Integer, ForeignKey("matches.id"), nullable=False, index=True),
    Column("role", String, nullable=False),  # "opening" | "replacement"
    Column("position", Integer, nullable=False),
    Column("card_id", Integer, ForeignKey("cards.card_id"), nullable=False),
    Column("kept", Boolean, nullable=True),  # only for opening hand cards
)

opponent_tags = Table(
    "opponent_tags",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("match_id", Integer, ForeignKey("matches.id"), nullable=False, index=True),
    Column("tag", String, nullable=False),
    Column("tag_key", String, nullable=False),  # casefolded, for comparing
    UniqueConstraint("match_id", "tag_key"),
)
