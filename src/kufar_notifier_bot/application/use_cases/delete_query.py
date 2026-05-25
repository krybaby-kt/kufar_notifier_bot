from dataclasses import dataclass
from typing import final
from uuid import UUID

from kufar_notifier_bot.application.exceptions import QueryNotFoundError
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class DeleteQueryUseCase:
    """Delete a user's query, ensuring they actually own it."""

    uow: UnitOfWorkProtocol

    async def __call__(self, *, user_id: int, query_id: UUID) -> None:
        async with self.uow as uow:
            entity = await uow.queries.get(query_id)
            if entity is None or entity.user_id != user_id:
                raise QueryNotFoundError(f"Query {query_id} not found")
            await uow.queries.delete(query_id)
