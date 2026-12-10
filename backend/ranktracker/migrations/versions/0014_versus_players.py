"""matches: both players as the VS screen showed them (ticket 32 of phase 2)

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-10
"""
import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("matches") as batch:
        batch.add_column(sa.Column("opponent_name", sa.String, nullable=True))
        batch.add_column(sa.Column("opponent_name_key", sa.String, nullable=True))
        batch.add_column(sa.Column("opponent_points", sa.Integer, nullable=True))
        batch.add_column(sa.Column("my_points", sa.Integer, nullable=True))
        batch.create_index("ix_matches_opponent_name_key", ["opponent_name_key"])


def downgrade() -> None:
    with op.batch_alter_table("matches") as batch:
        batch.drop_index("ix_matches_opponent_name_key")
        batch.drop_column("my_points")
        batch.drop_column("opponent_points")
        batch.drop_column("opponent_name_key")
        batch.drop_column("opponent_name")
