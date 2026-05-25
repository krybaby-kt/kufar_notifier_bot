from abc import abstractmethod
from typing import Protocol

from kufar_notifier_bot.application.interfaces.kufar_api import KufarItemDetails


class AdDetailsCacheProtocol(Protocol):
    """Shared cache for ``/item/{id}/rendered`` + ``/phone`` results.

    Ad description + seller phone are essentially static once the ad is
    posted — caching them across users (and across parser ticks) lets
    overlapping searches share the same fetched data, cutting Kufar
    load by an order of magnitude in high-traffic scenarios.

    Implementations should treat both ``get`` and ``set`` as best-effort
    — any infrastructure failure (Redis down, network blip, etc.)
    should be swallowed and logged. The bot must continue to work,
    just without caching, when the backend is unavailable.
    """

    @abstractmethod
    async def get(self, ad_id: int) -> KufarItemDetails | None:
        """Return cached details for ``ad_id`` or ``None`` on miss/error."""
        ...

    @abstractmethod
    async def set(self, ad_id: int, value: KufarItemDetails) -> None:
        """Store details with the implementation's TTL.

        ``KufarItemDetails(description=None, ...)`` SHOULD NOT be
        cached — a missing description indicates ``/rendered`` itself
        failed (network blip / 500) rather than the ad's true state.
        Implementations are expected to skip such writes silently so
        the next tick can retry.
        """
        ...
