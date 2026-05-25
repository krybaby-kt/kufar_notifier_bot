"""tiers + per-user tier/trial + per-query last_parsed_at

Revision ID: 0005
Revises: 0004
Create Date: 2026-05-22

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tiers",
        sa.Column("name", sa.String(length=16), nullable=False),
        sa.Column("query_limit", sa.Integer(), nullable=False),
        sa.Column("parse_interval_seconds", sa.Integer(), nullable=False),
        # price stored in копейки (1 BYN = 100 копеек) to match Kufar API conv.
        sa.Column("price_byn", sa.Integer(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("name"),
    )
    op.bulk_insert(
        sa.table(
            "tiers",
            sa.column("name", sa.String),
            sa.column("query_limit", sa.Integer),
            sa.column("parse_interval_seconds", sa.Integer),
            sa.column("price_byn", sa.Integer),
            sa.column("sort_order", sa.Integer),
        ),
        [
            {
                "name": "VIP",
                "query_limit": 1,
                "parse_interval_seconds": 60,
                "price_byn": 1000,
                "sort_order": 1,
            },
            {
                "name": "VIP+",
                "query_limit": 3,
                "parse_interval_seconds": 60,
                "price_byn": 1500,
                "sort_order": 2,
            },
            {
                "name": "PRO",
                "query_limit": 5,
                "parse_interval_seconds": 30,
                "price_byn": 3000,
                "sort_order": 3,
            },
            {
                "name": "PRO+",
                "query_limit": 10,
                "parse_interval_seconds": 15,
                "price_byn": 5000,
                "sort_order": 4,
            },
        ],
    )

    op.add_column(
        "users",
        sa.Column("subscription_tier", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("trial_until", sa.DateTime(timezone=True), nullable=True),
    )

    op.add_column(
        "queries",
        sa.Column("last_parsed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("queries", "last_parsed_at")
    op.drop_column("users", "trial_until")
    op.drop_column("users", "subscription_tier")
    op.drop_table("tiers")
