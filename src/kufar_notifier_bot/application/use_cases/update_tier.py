from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.application.dtos.tier import TierDTO
from kufar_notifier_bot.application.exceptions import (
    TierNotFoundError,
)
from kufar_notifier_bot.application.interfaces.mappers import DtoTierMapperProtocol
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol
from kufar_notifier_bot.domain.entities.tier import TierEntity


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class UpdateTierUseCase:
    """Admin operation: patch one or more editable fields of a tier.

    ``None`` for a field means "leave unchanged"; the tier name itself is
    immutable (it's the primary key and is referenced from users).
    """

    uow: UnitOfWorkProtocol
    tier_mapper: DtoTierMapperProtocol

    async def __call__(
        self,
        *,
        name: str,
        query_limit: int | None = None,
        parse_interval_seconds: int | None = None,
        price_byn: int | None = None,
    ) -> TierDTO:
        async with self.uow as uow:
            existing = await uow.tiers.get(name)
            if existing is None:
                raise TierNotFoundError(f"Tier {name!r} not found")
            updated = TierEntity(
                name=existing.name,
                query_limit=(
                    query_limit if query_limit is not None else existing.query_limit
                ),
                parse_interval_seconds=(
                    parse_interval_seconds
                    if parse_interval_seconds is not None
                    else existing.parse_interval_seconds
                ),
                price_byn=(price_byn if price_byn is not None else existing.price_byn),
                sort_order=existing.sort_order,
            )
            await uow.tiers.save(updated)
        return self.tier_mapper.to_dto(updated)
