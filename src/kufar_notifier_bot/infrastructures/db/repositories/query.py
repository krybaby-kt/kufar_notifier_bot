from dataclasses import dataclass
from datetime import datetime
from typing import final
from uuid import UUID

from sqlalchemy import delete, func, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from kufar_notifier_bot.application.interfaces.repositories import (
    QueryRepositoryProtocol,
)
from kufar_notifier_bot.domain.entities.query import QueryEntity
from kufar_notifier_bot.infrastructures.db.exceptions import (
    RepositoryConflictError,
    RepositorySaveError,
)
from kufar_notifier_bot.infrastructures.db.mappers.query_db_mapper import QueryDBMapper
from kufar_notifier_bot.infrastructures.db.models.query import QueryModel


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class QueryRepositorySQLAlchemy(QueryRepositoryProtocol):
    session: AsyncSession
    mapper: QueryDBMapper

    async def get(self, query_id: UUID) -> QueryEntity | None:
        try:
            stmt = select(QueryModel).where(QueryModel.id == query_id)
            result = await self.session.execute(stmt)
            model = result.scalar_one_or_none()
            return self.mapper.to_entity(model) if model else None
        except SQLAlchemyError as e:
            raise RepositorySaveError(f"Failed to get query {query_id}: {e}") from e

    async def list_by_user(self, user_id: int) -> list[QueryEntity]:
        try:
            stmt = (
                select(QueryModel)
                .where(QueryModel.user_id == user_id)
                .order_by(QueryModel.created_at.asc())
            )
            result = await self.session.execute(stmt)
            return [self.mapper.to_entity(m) for m in result.scalars().all()]
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to list queries for user {user_id}: {e}",
            ) from e

    async def list_all(self) -> list[QueryEntity]:
        try:
            stmt = select(QueryModel).order_by(QueryModel.created_at.desc())
            result = await self.session.execute(stmt)
            return [self.mapper.to_entity(m) for m in result.scalars().all()]
        except SQLAlchemyError as e:
            raise RepositorySaveError(f"Failed to list all queries: {e}") from e

    async def count_by_user(self, user_id: int) -> int:
        try:
            stmt = select(func.count(QueryModel.id)).where(
                QueryModel.user_id == user_id,
            )
            result = await self.session.execute(stmt)
            return int(result.scalar_one() or 0)
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to count queries for user {user_id}: {e}",
            ) from e

    async def add(self, query: QueryEntity) -> None:
        try:
            self.session.add(self.mapper.to_model(query))
        except IntegrityError as e:
            raise RepositoryConflictError(
                f"Conflict while saving query {query.id}: {e}",
            ) from e
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to save query {query.id}: {e}",
            ) from e

    async def save(self, query: QueryEntity) -> None:
        try:
            stmt = select(QueryModel).where(QueryModel.id == query.id)
            existing = (await self.session.execute(stmt)).scalar_one_or_none()
            if existing is None:
                self.session.add(self.mapper.to_model(query))
            else:
                self.mapper.update_model_from_entity(existing, query)
        except IntegrityError as e:
            raise RepositoryConflictError(
                f"Conflict while saving query {query.id}: {e}",
            ) from e
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to save query {query.id}: {e}",
            ) from e

    async def delete(self, query_id: UUID) -> None:
        try:
            await self.session.execute(
                delete(QueryModel).where(QueryModel.id == query_id),
            )
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to delete query {query_id}: {e}",
            ) from e

    async def set_last_parsed(self, query_id: UUID, at: datetime) -> None:
        try:
            await self.session.execute(
                update(QueryModel)
                .where(QueryModel.id == query_id)
                .values(last_parsed_at=at),
            )
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to stamp last_parsed_at on {query_id}: {e}",
            ) from e
