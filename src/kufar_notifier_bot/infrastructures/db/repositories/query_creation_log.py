from dataclasses import dataclass
from datetime import UTC, datetime
from typing import final

from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from kufar_notifier_bot.application.interfaces.repositories import (
    QueryCreationLogRepositoryProtocol,
)
from kufar_notifier_bot.infrastructures.db.exceptions import RepositorySaveError
from kufar_notifier_bot.infrastructures.db.models.query_creation_log import (
    QueryCreationLogModel,
)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class QueryCreationLogRepositorySQLAlchemy(QueryCreationLogRepositoryProtocol):
    session: AsyncSession

    async def add(self, user_id: int) -> None:
        try:
            self.session.add(
                QueryCreationLogModel(
                    user_id=user_id,
                    created_at=datetime.now(UTC),
                ),
            )
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to add creation log entry for {user_id}: {e}",
            ) from e

    async def count_since(self, user_id: int, since: datetime) -> int:
        try:
            stmt = select(func.count(QueryCreationLogModel.id)).where(
                QueryCreationLogModel.user_id == user_id,
                QueryCreationLogModel.created_at >= since,
            )
            result = await self.session.execute(stmt)
            return int(result.scalar_one() or 0)
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to count creations for {user_id}: {e}",
            ) from e

    async def oldest_since(
        self,
        user_id: int,
        since: datetime,
    ) -> datetime | None:
        try:
            stmt = select(func.min(QueryCreationLogModel.created_at)).where(
                QueryCreationLogModel.user_id == user_id,
                QueryCreationLogModel.created_at >= since,
            )
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none()
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to find oldest creation for {user_id}: {e}",
            ) from e
