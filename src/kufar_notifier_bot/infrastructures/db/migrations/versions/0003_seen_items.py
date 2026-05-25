"""query_seen_items table

Revision ID: 0003
Revises: 0002
Create Date: 2026-05-22

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "query_seen_items",
        sa.Column("query_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ad_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["query_id"],
            ["queries.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("query_id", "ad_id"),
    )
    op.create_index(
        "ix_query_seen_items_query_id",
        "query_seen_items",
        ["query_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_query_seen_items_query_id", table_name="query_seen_items")
    op.drop_table("query_seen_items")
