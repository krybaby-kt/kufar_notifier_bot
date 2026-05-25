from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.application.dtos.user import UserDTO
from kufar_notifier_bot.application.exceptions import (
    TierNotFoundError,
    UserNotFoundError,
)
from kufar_notifier_bot.application.interfaces.mappers import DtoUserMapperProtocol
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol
from kufar_notifier_bot.domain.value_objects.subscription_duration import (
    SubscriptionDuration,
)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class GrantSubscriptionUseCase:
    """Admin operation: grant/extend a user's subscription on ``tier_name``."""

    uow: UnitOfWorkProtocol
    user_mapper: DtoUserMapperProtocol

    async def __call__(
        self,
        *,
        user_id: int,
        tier_name: str,
        duration: SubscriptionDuration,
    ) -> UserDTO:
        async with self.uow as uow:
            user = await uow.users.get(user_id)
            if user is None:
                raise UserNotFoundError(f"User {user_id} not found")
            tier = await uow.tiers.get(tier_name)
            if tier is None:
                raise TierNotFoundError(f"Tier {tier_name!r} not found")
            updated = user.with_extended_subscription(
                tier_name=tier_name,
                duration=duration,
            )
            await uow.users.save(updated)
        return self.user_mapper.to_dto(updated)
