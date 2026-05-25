from datetime import UTC, datetime

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from kufar_notifier_bot.infrastructures.db.models.base import mapper_registry


@mapper_registry.mapped
class TierModel:
    """SQLAlchemy model for the ``tiers`` config table."""

    __tablename__ = "tiers"

    def __init__(
        self,
        *,
        name: str,
        query_limit: int,
        parse_interval_seconds: int,
        price_byn: int,
        sort_order: int,
        updated_at: datetime,
    ) -> None:
        self.name = name
        self.query_limit = query_limit
        self.parse_interval_seconds = parse_interval_seconds
        self.price_byn = price_byn
        self.sort_order = sort_order
        self.updated_at = updated_at

    name: Mapped[str] = mapped_column(
        String(length=16),
        primary_key=True,
        nullable=False,
    )
    query_limit: Mapped[int] = mapped_column(Integer, nullable=False)
    parse_interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    price_byn: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
