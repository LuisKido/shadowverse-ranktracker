"""cards.skill_text and cards.related_card_ids: what a card does and the cards it creates

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-09
"""
import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("cards") as batch:
        batch.add_column(sa.Column("skill_text", sa.String, nullable=False, server_default=""))
        batch.add_column(sa.Column("related_card_ids", sa.JSON, nullable=False, server_default="[]"))


def downgrade() -> None:
    with op.batch_alter_table("cards") as batch:
        batch.drop_column("related_card_ids")
        batch.drop_column("skill_text")
