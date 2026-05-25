"""queries: drop region_code + area_code, add region_filter (varchar)

Revision ID: 0008
Revises: 0007
Create Date: 2026-05-22

The geo picker simplified down to 7 flat options (6 oblasts + «Вся
Беларусь»), and for «Минская обл» we need to OR-include Минск город via
Kufar's ``rgn=v.or:5,7`` syntax. Storing the literal API string in a
single column is the simplest representation.
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("queries", "area_code")
    op.drop_column("queries", "region_code")
    op.add_column(
        "queries",
        sa.Column("region_filter", sa.String(length=32), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("queries", "region_filter")
    op.add_column(
        "queries",
        sa.Column("region_code", sa.Integer(), nullable=True),
    )
    op.add_column(
        "queries",
        sa.Column("area_code", sa.Integer(), nullable=True),
    )
