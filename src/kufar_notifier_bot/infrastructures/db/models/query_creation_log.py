from datetime import UTC, datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from kufar_notifier_bot.infrastructures.db.models.base import mapper_registry


@mapper_registry.mapped
class QueryCreationLogModel:
    """Append-only audit log of ``CreateQueryUseCase`` invocations.

    Survives query deletion (FK is to ``users``, not ``queries``) so the
    rate-limiter can't be evaded by ``delete + create`` loops.
    """

    __tablename__ = "query_creation_log"
    __table_args__ = (Index("ix_qcl_user_id_created_at", "user_id", "created_at"),)

    def __init__(
        self,
        *,
        user_id: int,
        created_at: datetime,
    ) -> None:
        self.user_id = user_id
        self.created_at = created_at

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
