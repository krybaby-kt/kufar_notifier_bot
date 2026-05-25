from dataclasses import dataclass
from datetime import UTC, datetime
from typing import final
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from kufar_notifier_bot.application.interfaces.repositories import (
    SeenItemRepositoryProtocol,
)
from kufar_notifier_bot.infrastructures.db.exceptions import RepositorySaveError
from kufar_notifier_bot.infrastructures.db.models.seen_item import SeenItemModel


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class SeenItemRepositorySQLAlchemy(SeenItemRepositoryProtocol):
    session: AsyncSession

    async def list_ids_for_query(self, query_id: UUID) -> set[int]:
        try:
            stmt = select(SeenItemModel.ad_id).where(
                SeenItemModel.query_id == query_id,
            )
            result = await self.session.execute(stmt)
            return {row[0] for row in result.all()}
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to list seen ad ids for query {query_id}: {e}",
            ) from e

    async def clear_for_query(self, query_id: UUID) -> None:
        try:
            await self.session.execute(
                delete(SeenItemModel).where(SeenItemModel.query_id == query_id),
            )
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to clear seen ids for query {query_id}: {e}",
            ) from e

    async def add_many(self, query_id: UUID, ad_ids: list[int]) -> None:
        if not ad_ids:
            return
        try:
            now = datetime.now(UTC)
            stmt = (
                pg_insert(SeenItemModel)
                .values(
                    [
                        {"query_id": query_id, "ad_id": ad_id, "seen_at": now}
                        for ad_id in ad_ids
                    ],
                )
                .on_conflict_do_nothing(index_elements=["query_id", "ad_id"])
            )
            await self.session.execute(stmt)
        except SQLAlchemyError as e:
            raise RepositorySaveError(
                f"Failed to record seen ads for query {query_id}: {e}",
            ) from e
