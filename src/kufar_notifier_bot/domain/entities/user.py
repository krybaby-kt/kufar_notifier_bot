from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import final

from kufar_notifier_bot.domain.exceptions import DomainValidationError
from kufar_notifier_bot.domain.value_objects.subscription_duration import (
    SubscriptionDuration,
)
from kufar_notifier_bot.domain.value_objects.user_status import UserStatus

TRIAL_TIER_NAME = "VIP"
TRIAL_DAYS = 1


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class UserEntity:
    """Domain Entity representing a Telegram user with business invariants."""

    id: int
    username: str | None
    status: UserStatus
    is_blocked: bool = False
    subscription_tier: str | None = None
    subscription_paid_until: datetime | None = None
    trial_until: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def __post_init__(self) -> None:
        if self.id <= 0:
            raise DomainValidationError("User ID must be greater than 0")
        if self.username is not None and (
            len(self.username) < 1 or len(self.username) > 64
        ):
            raise DomainValidationError(
                "Username must be between 1 and 64 characters when set",
            )
        if self.created_at > self.updated_at:
            raise DomainValidationError(
                "Created at cannot be later than updated at",
            )

    def has_active_subscription(self, now: datetime | None = None) -> bool:
        now = now or datetime.now(UTC)
        return (
            self.subscription_paid_until is not None
            and self.subscription_paid_until >= now
            and self.subscription_tier is not None
        )

    def has_active_trial(self, now: datetime | None = None) -> bool:
        now = now or datetime.now(UTC)
        return self.trial_until is not None and self.trial_until >= now

    def effective_tier_name(self, now: datetime | None = None) -> str | None:
        """Return the tier the user currently has access to, or ``None``.

        Paid subscription wins over trial. Trial gives access to the
        ``TRIAL_TIER_NAME`` plan (VIP by default).
        """
        now = now or datetime.now(UTC)
        if self.has_active_subscription(now):
            return self.subscription_tier
        if self.has_active_trial(now):
            return TRIAL_TIER_NAME
        return None

    def is_admin(self) -> bool:
        return self.status.value == "admin"

    def with_extended_subscription(
        self,
        *,
        tier_name: str,
        duration: SubscriptionDuration,
        now: datetime | None = None,
    ) -> "UserEntity":
        """Grant/extend a paid subscription on ``tier_name`` by ``duration``.

        Stacks on top of the existing ``paid_until`` if the user still has
        an active subscription on the *same* tier; otherwise starts from
        ``now``.
        """
        now = now or datetime.now(UTC)
        same_tier_active = (
            self.subscription_tier == tier_name and self.has_active_subscription(now)
        )
        base = self.subscription_paid_until if same_tier_active else now
        assert base is not None
        new_paid_until = base + timedelta(days=duration.days)
        return UserEntity(
            id=self.id,
            username=self.username,
            status=self.status,
            is_blocked=self.is_blocked,
            subscription_tier=tier_name,
            subscription_paid_until=new_paid_until,
            trial_until=self.trial_until,
            created_at=self.created_at,
            updated_at=now,
        )

    def with_trial_started(
        self,
        *,
        now: datetime | None = None,
        days: int = TRIAL_DAYS,
    ) -> "UserEntity":
        now = now or datetime.now(UTC)
        return UserEntity(
            id=self.id,
            username=self.username,
            status=self.status,
            is_blocked=self.is_blocked,
            subscription_tier=self.subscription_tier,
            subscription_paid_until=self.subscription_paid_until,
            trial_until=now + timedelta(days=days),
            created_at=self.created_at,
            updated_at=now,
        )
