from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.application.dtos.tier import TierDTO
from kufar_notifier_bot.application.interfaces.mappers import DtoTierMapperProtocol
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class ListTiersUseCase:
    """Return every configured tier, ordered by ``sort_order`` then name."""

    uow: UnitOfWorkProtocol
    tier_mapper: DtoTierMapperProtocol

    async def __call__(self) -> list[TierDTO]:
        async with self.uow as uow:
            entities = await uow.tiers.list_all()
        return [self.tier_mapper.to_dto(e) for e in entities]
