"""query filters: category + price

Revision ID: 0004
Revises: 0003
Create Date: 2026-05-22

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "queries",
        sa.Column("category_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "queries",
        sa.Column("category_label", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "queries",
        sa.Column("price_min_byn", sa.Integer(), nullable=True),
    )
    op.add_column(
        "queries",
        sa.Column("price_max_byn", sa.Integer(), nullable=True),
    )
    # The existing seen_items were collected with the old narrow filters
    # (cat=17010 hardcoded). After this migration the parser switches to
    # broader, configurable filters — wipe the cache so the next tick
    # re-bootstraps each query against the new outputs instead of flooding.
    op.execute("TRUNCATE TABLE query_seen_items")


def downgrade() -> None:
    op.drop_column("queries", "price_max_byn")
    op.drop_column("queries", "price_min_byn")
    op.drop_column("queries", "category_label")
    op.drop_column("queries", "category_id")
