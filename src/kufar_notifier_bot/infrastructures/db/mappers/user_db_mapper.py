from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.domain.entities.user import UserEntity
from kufar_notifier_bot.domain.value_objects.user_status import UserStatus
from kufar_notifier_bot.infrastructures.db.models.user import UserModel


@final
@dataclass(frozen=True, slots=True)
class UserDBMapper:
    """Mapper between ``UserEntity`` (domain) and ``UserModel`` (persistence)."""

    def to_entity(self, model: UserModel) -> UserEntity:
        return UserEntity(
            id=model.id,
            username=model.username,
            status=UserStatus(value=model.status),
            is_blocked=model.is_blocked,
            subscription_tier=model.subscription_tier,
            subscription_paid_until=model.subscription_paid_until,
            trial_until=model.trial_until,
            updated_at=model.updated_at,
            created_at=model.created_at,
        )

    def to_model(self, entity: UserEntity) -> UserModel:
        return UserModel(
            id=entity.id,
            username=entity.username,
            status=entity.status.value,
            is_blocked=entity.is_blocked,
            subscription_tier=entity.subscription_tier,
            subscription_paid_until=entity.subscription_paid_until,
            trial_until=entity.trial_until,
            updated_at=entity.updated_at,
            created_at=entity.created_at,
        )

    def update_model_from_entity(
        self,
        model: UserModel,
        entity: UserEntity,
    ) -> None:
        model.username = entity.username
        model.status = entity.status.value
        model.is_blocked = entity.is_blocked
        model.subscription_tier = entity.subscription_tier
        model.subscription_paid_until = entity.subscription_paid_until
        model.trial_until = entity.trial_until
