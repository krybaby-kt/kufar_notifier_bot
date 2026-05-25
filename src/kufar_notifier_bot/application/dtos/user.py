from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal, final


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class UserStatusDTO:
    value: Literal["user", "admin"]


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class UserDTO:
    """Application DTO for transferring user data between layers."""

    id: int
    username: str | None
    status: UserStatusDTO
    is_blocked: bool
    subscription_tier: str | None
    subscription_paid_until: datetime | None
    trial_until: datetime | None
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
