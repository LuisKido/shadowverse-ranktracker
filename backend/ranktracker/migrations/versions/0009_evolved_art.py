"""cards.evo_card_image_hash: the evolved art, to recognise followers on the field

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-09
"""
import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("cards") as batch:
        batch.add_column(sa.Column("evo_card_image_hash", sa.String, nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("cards") as batch:
        batch.drop_column("evo_card_image_hash")
