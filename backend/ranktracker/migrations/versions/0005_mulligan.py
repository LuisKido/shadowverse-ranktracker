"""mulligan: opening hand and replacements of a match

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-22
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "mulligan_cards",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("match_id", sa.Integer, sa.ForeignKey("matches.id"), nullable=False, index=True),
        sa.Column("role", sa.String, nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("card_id", sa.Integer, sa.ForeignKey("cards.card_id"), nullable=False),
        sa.Column("kept", sa.Boolean, nullable=True),
    )


def downgrade() -> None:
    op.drop_table("mulligan_cards")
