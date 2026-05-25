from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.application.dtos.query import QueryDTO
from kufar_notifier_bot.application.interfaces.mappers import DtoQueryMapperProtocol
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class ListUserQueriesUseCase:
    """Return all saved Kufar queries for a single user."""

    uow: UnitOfWorkProtocol
    query_mapper: DtoQueryMapperProtocol

    async def __call__(self, *, user_id: int) -> list[QueryDTO]:
        async with self.uow as uow:
            entities = await uow.queries.list_by_user(user_id)
        return [self.query_mapper.to_dto(e) for e in entities]
