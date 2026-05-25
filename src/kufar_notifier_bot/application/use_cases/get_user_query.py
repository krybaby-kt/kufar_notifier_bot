from dataclasses import dataclass
from typing import final
from uuid import UUID

from kufar_notifier_bot.application.dtos.query import QueryDTO
from kufar_notifier_bot.application.exceptions import QueryNotFoundError
from kufar_notifier_bot.application.interfaces.mappers import DtoQueryMapperProtocol
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class GetUserQueryUseCase:
    """Fetch a single query that belongs to ``user_id`` or raise.

    Used by the query-detail view in the bot — we want to make sure a user
    cannot peek at someone else's query by id.
    """

    uow: UnitOfWorkProtocol
    query_mapper: DtoQueryMapperProtocol

    async def __call__(self, *, user_id: int, query_id: UUID) -> QueryDTO:
        async with self.uow as uow:
            entity = await uow.queries.get(query_id)
            if entity is None or entity.user_id != user_id:
                raise QueryNotFoundError(f"Query {query_id} not found")
        return self.query_mapper.to_dto(entity)
