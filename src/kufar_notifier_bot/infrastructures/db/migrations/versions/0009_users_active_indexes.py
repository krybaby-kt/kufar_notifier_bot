"""users: partial indexes for the parser orchestrator's active-user lookup

Revision ID: 0009
Revises: 0008
Create Date: 2026-05-23

``UserRepositorySQLAlchemy.list_active_user_ids`` runs every 30 sec from
the parser orchestrator to figure out which per-user workers should be
spawned. With a thousand+ users (mostly inactive/expired), a sequential
scan starts to add up; partial indexes on the two «active» conditions
let Postgres use a bitmap-or scan and ignore the bulk of rows.

Both indexes are partial — they only contain rows where the relevant
field is non-null AND the user isn't blocked. Most users have only one
of paid/trial set, so this keeps each index small.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_users_active_paid",
        "users",
        ["subscription_paid_until"],
        postgresql_where=("is_blocked = false AND subscription_paid_until IS NOT NULL"),
    )
    op.create_index(
        "ix_users_active_trial",
        "users",
        ["trial_until"],
        postgresql_where=("is_blocked = false AND trial_until IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_users_active_trial", table_name="users")
    op.drop_index("ix_users_active_paid", table_name="users")
