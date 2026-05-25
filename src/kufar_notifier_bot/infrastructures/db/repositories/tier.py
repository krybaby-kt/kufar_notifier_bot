from dataclasses import dataclass
from typing import final

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from kufar_notifier_bot.application.interfaces.repositories import (
    TierRepositoryProtocol,
)
from kufar_notifier_bot.domain.entities.tier import TierEntity
from kufar_notifier_bot.infrastructures.db.exceptions import (
    RepositoryConflictError,
    RepositorySaveError,
)
from kufar_notifier_bot.infrastructures.db.mappers.tier_db_mapper import TierDBMapper
from kufar_notifier_bot.infrastructures.db.models.tier import TierModel


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class TierRepositorySQLAlchemy(TierRepositoryProtocol):
    session: AsyncSession
    mapper: TierDBMapper

    async def list_all(self) -> list[TierEntity]:
        try:
            stmt = select(TierModel).order_by(
                TierModel.sort_order,
                TierModel.name,
            )
            result = await self.session.execute(stmt)
            return [self.mapper.to_entity(m) for m in result.scalars().all()]
        except SQLAlchemyError as e:
            raise RepositorySaveError(f"Failed to list tiers: {e}") from e

    async def get(self, name: str) -> TierEntity | None:
        try:
            stmt = select(TierModel).where(TierModel.name == name)
            result = await self.session.execute(stmt)
            model = result.scalar_one_or_none()
            return self.mapper.to_entity(model) if model else None
        except SQLAlchemyError as e:
            raise RepositorySaveError(f"Failed to get tier {name!r}: {e}") from e

    async def save(self, tier: TierEntity) -> None:
        try:
            stmt = select(TierModel).where(TierModel.name == tier.name)
            existing = (await self.session.execute(stmt)).scalar_one_or_none()
            if existing is None:
                from datetime import UTC, datetime

                self.session.add(
                    TierModel(
                        name=tier.name,
                        query_limit=tier.query_limit,
                        parse_interval_seconds=tier.parse_interval_seconds,
                        price_byn=tier.price_byn,
                        sort_order=tier.sort_order,
                        updated_at=datetime.now(UTC),
                    ),
                )
            else:
                self.mapper.update_model_from_entity(existing, tier)
        except IntegrityError as e:
            raise RepositoryConflictError(
                f"Conflict while saving tier {tier.name!r}: {e}",
            ) from e
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to save tier {tier.name!r}: {e}",
            ) from e
