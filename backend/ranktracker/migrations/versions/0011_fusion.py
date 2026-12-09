"""match_events.fusion: a card with Fusion seen enlarged, played or not (ticket 15)

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-09
"""
import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("match_events") as batch:
        batch.add_column(sa.Column("fusion", sa.String, nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("match_events") as batch:
        batch.drop_column("fusion")
