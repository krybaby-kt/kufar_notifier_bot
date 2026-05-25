from datetime import UTC, datetime, timedelta

import pytest

from kufar_notifier_bot.domain.entities.user import TRIAL_TIER_NAME, UserEntity
from kufar_notifier_bot.domain.exceptions import DomainValidationError
from kufar_notifier_bot.domain.value_objects.user_status import UserStatus


def _user(**overrides: object) -> UserEntity:
    """Build a UserEntity with sensible defaults — override only what the test cares about."""
    now = datetime.now(UTC)
    defaults: dict[str, object] = {
        "id": 1,
        "username": "alice",
        "status": UserStatus(value="user"),
        "created_at": now - timedelta(days=10),
        "updated_at": now,
    }
    defaults.update(overrides)
    return UserEntity(**defaults)  # type: ignore[arg-type]


class TestUserEntityValidation:
    def test_rejects_zero_or_negative_id(self) -> None:
        with pytest.raises(DomainValidationError):
            _user(id=0)
        with pytest.raises(DomainValidationError):
            _user(id=-5)

    def test_allows_null_username(self) -> None:
        user = _user(username=None)
        assert user.username is None

    def test_rejects_too_long_username(self) -> None:
        with pytest.raises(DomainValidationError):
            _user(username="a" * 65)

    def test_rejects_created_after_updated(self) -> None:
        now = datetime.now(UTC)
        with pytest.raises(DomainValidationError):
            _user(created_at=now, updated_at=now - timedelta(seconds=1))


class TestEffectiveTierName:
    """Paid subscription wins over trial; missing both → ``None``."""

    def test_returns_paid_tier_when_active(self) -> None:
        now = datetime.now(UTC)
        user = _user(
            subscription_tier="PRO+",
            subscription_paid_until=now + timedelta(days=5),
        )
        assert user.effective_tier_name(now) == "PRO+"

    def test_returns_trial_tier_when_only_trial_active(self) -> None:
        now = datetime.now(UTC)
        user = _user(trial_until=now + timedelta(hours=12))
        assert user.effective_tier_name(now) == TRIAL_TIER_NAME

    def test_paid_subscription_wins_over_active_trial(self) -> None:
        now = datetime.now(UTC)
        user = _user(
            subscription_tier="VIP+",
            subscription_paid_until=now + timedelta(days=30),
            trial_until=now + timedelta(hours=2),
        )
        assert user.effective_tier_name(now) == "VIP+"

    def test_returns_none_when_both_expired(self) -> None:
        now = datetime.now(UTC)
        user = _user(
            subscription_tier="PRO",
            subscription_paid_until=now - timedelta(days=1),
            trial_until=now - timedelta(hours=1),
        )
        assert user.effective_tier_name(now) is None

    def test_returns_none_when_never_subscribed(self) -> None:
        assert _user().effective_tier_name() is None

    def test_subscription_with_null_tier_is_ignored(self) -> None:
        now = datetime.now(UTC)
        user = _user(
            subscription_tier=None,
            subscription_paid_until=now + timedelta(days=5),
        )
        assert user.effective_tier_name(now) is None


class TestIsAdmin:
    def test_user_status_is_not_admin(self) -> None:
        assert _user(status=UserStatus(value="user")).is_admin() is False

    def test_admin_status_is_admin(self) -> None:
        assert _user(status=UserStatus(value="admin")).is_admin() is True
