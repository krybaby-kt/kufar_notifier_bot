from abc import abstractmethod
from typing import Protocol

from kufar_notifier_bot.application.interfaces.repositories import (
    QueryCreationLogRepositoryProtocol,
    QueryRepositoryProtocol,
    SeenItemRepositoryProtocol,
    TierRepositoryProtocol,
    UserRepositoryProtocol,
)


class UnitOfWorkProtocol(Protocol):
    """Unit of Work that exposes every repository under a single transaction."""

    users: UserRepositoryProtocol
    queries: QueryRepositoryProtocol
    seen_items: SeenItemRepositoryProtocol
    tiers: TierRepositoryProtocol
    creation_log: QueryCreationLogRepositoryProtocol

    @abstractmethod
    async def __aenter__(self) -> "UnitOfWorkProtocol": ...

    @abstractmethod
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None: ...

    @abstractmethod
    async def commit(self) -> None: ...

    @abstractmethod
    async def rollback(self) -> None: ...
