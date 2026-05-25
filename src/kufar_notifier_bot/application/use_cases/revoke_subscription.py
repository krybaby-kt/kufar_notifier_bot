from dataclasses import dataclass
from datetime import UTC, datetime
from typing import final

from kufar_notifier_bot.application.dtos.user import UserDTO
from kufar_notifier_bot.application.exceptions import UserNotFoundError
from kufar_notifier_bot.application.interfaces.mappers import DtoUserMapperProtocol
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol
from kufar_notifier_bot.domain.entities.user import UserEntity


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class RevokeSubscriptionUseCase:
    """Admin operation: drop a user's active access (paid + trial both).

    We clear ``subscription_tier``, ``subscription_paid_until`` AND
    ``trial_until`` — otherwise a user might still ride out their trial
    after a paid revoke, which usually isn't what the admin intends.
    """

    uow: UnitOfWorkProtocol
    user_mapper: DtoUserMapperProtocol

    async def __call__(self, *, user_id: int) -> UserDTO:
        async with self.uow as uow:
            user = await uow.users.get(user_id)
            if user is None:
                raise UserNotFoundError(f"User {user_id} not found")
            updated = UserEntity(
                id=user.id,
                username=user.username,
                status=user.status,
                is_blocked=user.is_blocked,
                subscription_tier=None,
                subscription_paid_until=None,
                trial_until=None,
                created_at=user.created_at,
                updated_at=datetime.now(UTC),
            )
            await uow.users.save(updated)
        return self.user_mapper.to_dto(updated)
