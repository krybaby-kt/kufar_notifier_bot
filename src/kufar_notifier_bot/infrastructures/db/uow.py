from dataclasses import dataclass
import logging
from typing import final

from sqlalchemy.ext.asyncio import AsyncSession

from kufar_notifier_bot.application.interfaces.repositories import (
    QueryCreationLogRepositoryProtocol,
    QueryRepositoryProtocol,
    SeenItemRepositoryProtocol,
    TierRepositoryProtocol,
    UserRepositoryProtocol,
)
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol

logger = logging.getLogger(__name__)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class UnitOfWorkSQLAlchemy(UnitOfWorkProtocol):
    """SQLAlchemy implementation of the Unit of Work pattern.

    Wraps a single ``AsyncSession`` and exposes every repository under one
    transaction.
    """

    session: AsyncSession
    users: UserRepositoryProtocol
    queries: QueryRepositoryProtocol
    seen_items: SeenItemRepositoryProtocol
    tiers: TierRepositoryProtocol
    creation_log: QueryCreationLogRepositoryProtocol

    async def __aenter__(self) -> "UnitOfWorkSQLAlchemy":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        if exc_type is not None:
            logger.warning(
                "Transaction rolled back due to %s: %s",
                exc_type.__name__,
                exc_val,
            )
            await self.rollback()
        else:
            await self.commit()

    async def commit(self) -> None:
        await self.session.commit()

    async def rollback(self) -> None:
        await self.session.rollback()
