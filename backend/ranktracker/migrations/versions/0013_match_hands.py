"""match_hands: my hand at the start of each of my turns, as live read it (ticket 14)

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-10
"""
import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "match_hands",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("match_id", sa.Integer, sa.ForeignKey("matches.id"), nullable=False, index=True),
        sa.Column("turn_number", sa.Integer, nullable=False),
        sa.Column("count", sa.Integer, nullable=True),
        sa.Column("cards", sa.JSON, nullable=False),
        sa.UniqueConstraint("match_id", "turn_number"),
    )


def downgrade() -> None:
    op.drop_table("match_hands")
