"""matches and their turn events

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-22
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "matches",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("deck_list_id", sa.Integer, sa.ForeignKey("deck_lists.id"), nullable=False, index=True),
        sa.Column("turn_order", sa.String, nullable=False),
        sa.Column("mode", sa.String, nullable=False),
        sa.Column("format", sa.String, nullable=False),
        sa.Column("opponent_class_id", sa.Integer, nullable=True),
        sa.Column("turn_index", sa.Integer, nullable=False),
        sa.Column("result", sa.String, nullable=True),
        sa.Column("concession", sa.Boolean, nullable=False),
        sa.Column("record_status", sa.String, nullable=True),
        sa.Column("note", sa.String, nullable=False),
        sa.Column("started_at", sa.DateTime, nullable=False),
        sa.Column("closed_at", sa.DateTime, nullable=True),
    )
    op.create_table(
        "match_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("match_id", sa.Integer, sa.ForeignKey("matches.id"), nullable=False, index=True),
        sa.Column("player", sa.String, nullable=False),
        sa.Column("turn_number", sa.Integer, nullable=False),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("card_id", sa.Integer, sa.ForeignKey("cards.card_id"), nullable=False),
        sa.Column("recorded_at", sa.DateTime, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("match_events")
    op.drop_table("matches")
