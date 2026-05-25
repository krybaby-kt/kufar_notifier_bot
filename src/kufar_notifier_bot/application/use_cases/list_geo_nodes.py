from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.application.interfaces.kufar_api import (
    KufarGeoApiClientProtocol,
    KufarGeoNode,
)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class ListGeoNodesUseCase:
    """Return the full geo tree fetched from Kufar."""

    geo_client: KufarGeoApiClientProtocol

    async def __call__(self) -> list[KufarGeoNode]:
        return await self.geo_client.list_regions()
