"""decks and their deck lists

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-22
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "decks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("class_id", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "deck_lists",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("deck_id", sa.Integer, sa.ForeignKey("decks.id"), nullable=False, index=True),
        sa.Column("deck_hash", sa.String, nullable=False),
        sa.Column("battle_format", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "deck_list_cards",
        sa.Column("deck_list_id", sa.Integer, sa.ForeignKey("deck_lists.id"), primary_key=True),
        sa.Column("card_id", sa.Integer, sa.ForeignKey("cards.card_id"), primary_key=True),
        sa.Column("copies", sa.Integer, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("deck_list_cards")
    op.drop_table("deck_lists")
    op.drop_table("decks")
