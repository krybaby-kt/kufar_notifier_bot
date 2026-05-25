from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.application.dtos.query import QueryDTO
from kufar_notifier_bot.application.dtos.user import UserDTO
from kufar_notifier_bot.application.interfaces.mappers import (
    DtoQueryMapperProtocol,
    DtoUserMapperProtocol,
)
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class ListAllQueriesUseCase:
    """Admin operation: list every saved query, paired with its owner."""

    uow: UnitOfWorkProtocol
    query_mapper: DtoQueryMapperProtocol
    user_mapper: DtoUserMapperProtocol

    async def __call__(self) -> list[tuple[QueryDTO, UserDTO]]:
        async with self.uow as uow:
            queries = await uow.queries.list_all()
            user_ids = list({q.user_id for q in queries})
            users = {u.id: u for u in await uow.users.list_by_ids(user_ids)}
        pairs: list[tuple[QueryDTO, UserDTO]] = []
        for q in queries:
            owner = users.get(q.user_id)
            if owner is None:
                continue
            pairs.append(
                (self.query_mapper.to_dto(q), self.user_mapper.to_dto(owner)),
            )
        return pairs
