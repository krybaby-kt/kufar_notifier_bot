"""queries: add ``is_active`` flag — user can pause parsing per-query

Revision ID: 0011
Revises: 0010
Create Date: 2026-05-24

When False the per-user parser worker silently skips this query on its
tick. Default True so existing queries keep parsing as before. The
toggle is exposed in the bot UI on the query-detail card.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "queries",
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )


def downgrade() -> None:
    op.drop_column("queries", "is_active")
