from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from kufar_notifier_bot.infrastructures.db.models.base import mapper_registry


@mapper_registry.mapped
class SeenItemModel:
    """Junction table: which Kufar ad ids have been pushed for each query."""

    __tablename__ = "query_seen_items"
    __table_args__ = (Index("ix_query_seen_items_query_id", "query_id"),)

    def __init__(
        self,
        *,
        query_id: UUID,
        ad_id: int,
        seen_at: datetime,
    ) -> None:
        self.query_id = query_id
        self.ad_id = ad_id
        self.seen_at = seen_at

    query_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("queries.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    ad_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        nullable=False,
    )
    seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
