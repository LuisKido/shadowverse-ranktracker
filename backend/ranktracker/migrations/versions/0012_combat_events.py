"""match_events.other_card_id and at_leader: attacks and destroyed followers (ticket 28)

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-09
"""
import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("match_events") as batch:
        batch.add_column(sa.Column("other_card_id", sa.Integer, sa.ForeignKey("cards.card_id", name="fk_match_events_other_card"), nullable=True))
        batch.add_column(sa.Column("at_leader", sa.Boolean, nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("match_events") as batch:
        batch.drop_column("at_leader")
        batch.drop_column("other_card_id")
