import asyncio
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import final
from uuid import UUID

from kufar_notifier_bot.application.dtos.kufar_item import KufarItemDTO
from kufar_notifier_bot.application.interfaces.kufar_api import (
    KufarApiClientProtocol,
)
from kufar_notifier_bot.application.interfaces.mappers import (
    DtoKufarItemMapperProtocol,
)
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol
from kufar_notifier_bot.domain.entities.kufar_item import KufarItemEntity


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class ParseQueryUseCase:
    """Fetch fresh Kufar results for one user query and diff against seen ids.

    Reads the query's saved filters (``category_id``, ``price_min/max_byn``)
    from the DB row and applies them to the API call. First run for a given
    query is a silent bootstrap (no notification).
    """

    uow: UnitOfWorkProtocol
    api_client: KufarApiClientProtocol
    item_mapper: DtoKufarItemMapperProtocol
    page_size: int = 200
    max_description_fetches: int = 30
    bootstrap_grace: timedelta = timedelta(minutes=10)

    async def __call__(
        self,
        *,
        query_id: UUID,
        query_text: str,
        query_created_at: datetime,
        category_id: int | None = None,
        price_min_byn: int | None = None,
        price_max_byn: int | None = None,
        region_filter: str | None = None,
        title_only: bool = False,
    ) -> list[KufarItemDTO]:
        fetched = await self.api_client.search(
            query_text,
            category_id=category_id,
            price_min_byn=price_min_byn,
            price_max_byn=price_max_byn,
            region_filter=region_filter,
            title_only=title_only,
            size=self.page_size,
        )
        if not fetched:
            return []

        async with self.uow as uow:
            seen = await uow.seen_items.list_ids_for_query(query_id)
            is_bootstrap = not seen
            new_items = [item for item in fetched if item.ad_id not in seen]
            if new_items:
                await uow.seen_items.add_many(
                    query_id,
                    [item.ad_id for item in new_items],
                )

        if is_bootstrap:
            cutoff = query_created_at - self.bootstrap_grace
            new_items = [
                item
                for item in new_items
                if item.list_time is not None and item.list_time >= cutoff
            ]
            if not new_items:
                return []

        enriched = await self._attach_details(new_items)
        return [self.item_mapper.to_dto(item) for item in enriched]

    async def _attach_details(
        self,
        items: list[KufarItemEntity],
    ) -> list[KufarItemEntity]:
        if not items:
            return items
        to_fetch = items[: self.max_description_fetches]
        details = await asyncio.gather(
            *(self.api_client.get_item_details(item.ad_id) for item in to_fetch),
            return_exceptions=True,
        )
        result: list[KufarItemEntity] = []
        for item, det in zip(to_fetch, details, strict=False):
            if isinstance(det, BaseException):
                result.append(item)
                continue
            result.append(
                replace(
                    item,
                    description=det.description,
                    phone_hidden=det.phone_hidden,
                ),
            )
        result.extend(items[self.max_description_fetches :])
        return result
