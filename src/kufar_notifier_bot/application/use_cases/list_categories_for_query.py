from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.application.interfaces.kufar_api import (
    KufarCategoryBucket,
    KufarCountApiClientProtocol,
)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class ListCategoriesForQueryUseCase:
    """Fetch categories where ``query_text`` has matches on Kufar."""

    count_client: KufarCountApiClientProtocol

    async def __call__(
        self,
        query_text: str,
        *,
        limit: int | None = None,
    ) -> list[KufarCategoryBucket]:
        return await self.count_client.count_by_category(query_text, limit=limit)
