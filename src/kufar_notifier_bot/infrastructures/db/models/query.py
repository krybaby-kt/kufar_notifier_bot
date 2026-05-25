from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from kufar_notifier_bot.infrastructures.db.models.base import mapper_registry

if TYPE_CHECKING:
    from kufar_notifier_bot.infrastructures.db.models.user import UserModel


@mapper_registry.mapped
class QueryModel:
    """SQLAlchemy model for the ``queries`` table."""

    __tablename__ = "queries"
    __table_args__ = (Index("ix_queries_user_id", "user_id"),)

    def __init__(
        self,
        *,
        id: UUID,
        user_id: int,
        query: str,
        category_id: int | None,
        category_label: str | None,
        price_min_byn: int | None,
        price_max_byn: int | None,
        region_filter: str | None,
        geo_label: str | None,
        title_only: bool,
        is_active: bool,
        last_parsed_at: datetime | None,
        created_at: datetime,
    ) -> None:
        self.id = id
        self.user_id = user_id
        self.query = query
        self.category_id = category_id
        self.category_label = category_label
        self.price_min_byn = price_min_byn
        self.price_max_byn = price_max_byn
        self.region_filter = region_filter
        self.geo_label = geo_label
        self.title_only = title_only
        self.is_active = is_active
        self.last_parsed_at = last_parsed_at
        self.created_at = created_at

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    query: Mapped[str] = mapped_column(String(length=255), nullable=False)
    category_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    category_label: Mapped[str | None] = mapped_column(
        String(length=128),
        nullable=True,
    )
    price_min_byn: Mapped[int | None] = mapped_column(Integer, nullable=True)
    price_max_byn: Mapped[int | None] = mapped_column(Integer, nullable=True)
    region_filter: Mapped[str | None] = mapped_column(
        String(length=32),
        nullable=True,
    )
    geo_label: Mapped[str | None] = mapped_column(String(length=128), nullable=True)
    title_only: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    last_parsed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    user: Mapped["UserModel"] = relationship("UserModel", back_populates="queries")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )

    def __repr__(self) -> str:
        return (
            f"<QueryModel(id={self.id!s}, user_id={self.user_id}, "
            f"query={self.query!r}, cat={self.category_id}, "
            f"rgn={self.region_filter!r})>"
        )
