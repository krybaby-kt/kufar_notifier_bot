from abc import abstractmethod
from typing import Protocol

from kufar_notifier_bot.application.dtos.kufar_item import KufarItemDTO
from kufar_notifier_bot.application.dtos.query import QueryDTO


class ItemNotifierProtocol(Protocol):
    """Push freshly-discovered Kufar items to a specific Telegram user."""

    @abstractmethod
    async def notify(
        self,
        *,
        user_id: int,
        query: QueryDTO,
        items: list[KufarItemDTO],
        query_index: int | None = None,
    ) -> None:
        """``query_index`` (optional, 1-based) is the position of this
        query in the user's list — matches the numbering shown in the
        «Твои запросы» menu, so the user can map a notification batch
        to a row in the UI. ``None`` omits the «Запрос #N» line.
        """
        ...
