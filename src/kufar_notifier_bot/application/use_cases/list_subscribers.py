from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.application.dtos.user import UserDTO
from kufar_notifier_bot.application.interfaces.mappers import DtoUserMapperProtocol
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class ListSubscribersUseCase:
    """Admin operation: list every user with an active paid subscription."""

    uow: UnitOfWorkProtocol
    user_mapper: DtoUserMapperProtocol

    async def __call__(self) -> list[UserDTO]:
        async with self.uow as uow:
            entities = await uow.users.list_subscribers()
        return [self.user_mapper.to_dto(e) for e in entities]
