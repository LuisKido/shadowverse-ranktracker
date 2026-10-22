"""opponent tags of a match

Revision ID: 0006
Revises: 0005
Create Date: 2026-10-22
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "opponent_tags",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("match_id", sa.Integer, sa.ForeignKey("matches.id"), nullable=False, index=True),
        sa.Column("tag", sa.String, nullable=False),
        sa.Column("tag_key", sa.String, nullable=False),
        sa.UniqueConstraint("match_id", "tag_key"),
    )


def downgrade() -> None:
    op.drop_table("opponent_tags")
