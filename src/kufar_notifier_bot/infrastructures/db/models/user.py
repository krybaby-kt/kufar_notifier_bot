from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from kufar_notifier_bot.infrastructures.db.models.base import mapper_registry

if TYPE_CHECKING:
    from kufar_notifier_bot.infrastructures.db.models.query import QueryModel


@mapper_registry.mapped
class UserModel:
    """SQLAlchemy model for the ``users`` table."""

    __tablename__ = "users"
    __table_args__ = (Index("ix_users_username", "username"),)

    def __init__(
        self,
        *,
        id: int,
        username: str | None,
        status: str,
        is_blocked: bool,
        subscription_tier: str | None,
        subscription_paid_until: datetime | None,
        trial_until: datetime | None,
        updated_at: datetime,
        created_at: datetime,
    ) -> None:
        self.id = id
        self.username = username
        self.status = status
        self.is_blocked = is_blocked
        self.subscription_tier = subscription_tier
        self.subscription_paid_until = subscription_paid_until
        self.trial_until = trial_until
        self.updated_at = updated_at
        self.created_at = created_at

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, nullable=False)
    username: Mapped[str | None] = mapped_column(String(length=64), nullable=True)
    status: Mapped[str] = mapped_column(String(length=16), nullable=False)
    is_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    subscription_tier: Mapped[str | None] = mapped_column(
        String(length=16),
        nullable=True,
    )
    subscription_paid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    trial_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    queries: Mapped[list["QueryModel"]] = relationship(
        "QueryModel",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )

    def __repr__(self) -> str:
        return (
            f"<UserModel(id={self.id}, username={self.username!r}, "
            f"tier={self.subscription_tier!r})>"
        )
