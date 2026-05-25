"""queries.region_code / area_code / geo_label

Revision ID: 0007
Revises: 0006
Create Date: 2026-05-22

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "queries",
        sa.Column("region_code", sa.Integer(), nullable=True),
    )
    op.add_column(
        "queries",
        sa.Column("area_code", sa.Integer(), nullable=True),
    )
    op.add_column(
        "queries",
        sa.Column("geo_label", sa.String(length=128), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("queries", "geo_label")
    op.drop_column("queries", "area_code")
    op.drop_column("queries", "region_code")
