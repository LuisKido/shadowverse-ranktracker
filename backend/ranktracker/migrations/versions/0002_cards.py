"""cards catalog and its sync history

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-22
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cards",
        sa.Column("card_id", sa.Integer, primary_key=True),
        sa.Column("base_card_id", sa.Integer, nullable=False, index=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("search_name", sa.String, nullable=False),
        sa.Column("cost", sa.Integer, nullable=False),
        sa.Column("atk", sa.Integer, nullable=False),
        sa.Column("life", sa.Integer, nullable=False),
        sa.Column("class_id", sa.Integer, nullable=False),
        sa.Column("type", sa.Integer, nullable=False),
        sa.Column("card_set_id", sa.Integer, nullable=False),
        sa.Column("rarity", sa.Integer, nullable=False),
        sa.Column("is_token", sa.Boolean, nullable=False),
        sa.Column("is_include_rotation", sa.Boolean, nullable=False),
        sa.Column("card_image_hash", sa.String, nullable=False),
    )
    op.create_table(
        "catalog_syncs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("catalog_syncs")
    op.drop_table("cards")
