"""queries: add ``title_only`` flag for «искать только в названии» UX

Revision ID: 0010
Revises: 0009
Create Date: 2026-05-23

When True the bot sends ``ot=1`` to Kufar's search API so matches are
restricted to ad titles only — fewer false positives from descriptions
mentioning the keyword in passing. Default False preserves prior
behavior (search both title and description).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "queries",
        sa.Column(
            "title_only",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )


def downgrade() -> None:
    op.drop_column("queries", "title_only")
