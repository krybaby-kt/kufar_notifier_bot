from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.application.dtos.user import UserDTO
from kufar_notifier_bot.application.interfaces.mappers import DtoUserMapperProtocol
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol
from kufar_notifier_bot.domain.entities.user import UserEntity
from kufar_notifier_bot.domain.value_objects.user_status import UserStatus


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class GetOrCreateUserUseCase:
    """Lookup or register a Telegram user. Brand-new users get a trial.

    Bot calls this on every incoming update; existing users only get their
    cached ``username`` field refreshed. Admin promotion is done by hand
    in the DB.
    """

    uow: UnitOfWorkProtocol
    user_mapper: DtoUserMapperProtocol

    async def __call__(self, *, user_id: int, username: str | None) -> UserDTO:
        async with self.uow as uow:
            user = await uow.users.get(user_id)
            if user is None:
                user = UserEntity(
                    id=user_id,
                    username=username,
                    status=UserStatus(value="user"),
                ).with_trial_started()
                await uow.users.save(user)
            elif user.username != username:
                user = UserEntity(
                    id=user.id,
                    username=username,
                    status=user.status,
                    is_blocked=user.is_blocked,
                    subscription_tier=user.subscription_tier,
                    subscription_paid_until=user.subscription_paid_until,
                    trial_until=user.trial_until,
                    created_at=user.created_at,
                )
                await uow.users.save(user)
        return self.user_mapper.to_dto(user)
