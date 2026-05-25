from abc import abstractmethod
from datetime import datetime
from typing import Protocol
from uuid import UUID

from kufar_notifier_bot.domain.entities.query import QueryEntity
from kufar_notifier_bot.domain.entities.tier import TierEntity
from kufar_notifier_bot.domain.entities.user import UserEntity


class TierRepositoryProtocol(Protocol):
    """Read/write access to the ``tiers`` configuration table."""

    @abstractmethod
    async def list_all(self) -> list[TierEntity]: ...

    @abstractmethod
    async def get(self, name: str) -> TierEntity | None: ...

    @abstractmethod
    async def save(self, tier: TierEntity) -> None: ...


class QueryCreationLogRepositoryProtocol(Protocol):
    """Append-only audit log of query creations used by the rate-limiter."""

    @abstractmethod
    async def add(self, user_id: int) -> None: ...

    @abstractmethod
    async def count_since(self, user_id: int, since: datetime) -> int: ...

    @abstractmethod
    async def oldest_since(
        self,
        user_id: int,
        since: datetime,
    ) -> datetime | None:
        """Return the earliest creation timestamp in the window, if any."""
        ...


class SeenItemRepositoryProtocol(Protocol):
    """Tracks which Kufar ad ids have already been pushed for a given query."""

    @abstractmethod
    async def list_ids_for_query(self, query_id: UUID) -> set[int]: ...

    @abstractmethod
    async def add_many(self, query_id: UUID, ad_ids: list[int]) -> None: ...

    @abstractmethod
    async def clear_for_query(self, query_id: UUID) -> None:
        """Drop all seen ids for a query — used when its filters change."""
        ...


class UserRepositoryProtocol(Protocol):
    """Protocol for a user repository."""

    @abstractmethod
    async def get(self, user_id: int) -> UserEntity | None: ...

    @abstractmethod
    async def save(self, user: UserEntity) -> None: ...

    @abstractmethod
    async def list_subscribers(self) -> list[UserEntity]:
        """Return users with an active subscription."""
        ...

    @abstractmethod
    async def list_by_ids(self, ids: list[int]) -> list[UserEntity]:
        """Batch-load users by their telegram ids."""
        ...

    @abstractmethod
    async def list_active_user_ids(self, now: datetime) -> list[int]:
        """Return ids of users eligible for parsing right now.

        «Eligible» = not blocked AND has either an active paid
        subscription (``subscription_paid_until >= now``) or an active
        trial (``trial_until >= now``). Used by the parser orchestrator
        to decide which per-user workers should be running.
        """
        ...


class QueryRepositoryProtocol(Protocol):
    """Protocol for a query repository."""

    @abstractmethod
    async def get(self, query_id: UUID) -> QueryEntity | None: ...

    @abstractmethod
    async def list_by_user(self, user_id: int) -> list[QueryEntity]: ...

    @abstractmethod
    async def list_all(self) -> list[QueryEntity]: ...

    @abstractmethod
    async def count_by_user(self, user_id: int) -> int: ...

    @abstractmethod
    async def add(self, query: QueryEntity) -> None: ...

    @abstractmethod
    async def save(self, query: QueryEntity) -> None:
        """Upsert a query: insert when new, otherwise patch mutable fields."""
        ...

    @abstractmethod
    async def delete(self, query_id: UUID) -> None: ...

    @abstractmethod
    async def set_last_parsed(self, query_id: UUID, at: datetime) -> None:
        """Stamp the query's ``last_parsed_at`` field — called after every
        successful parser tick, to support per-tier cadence.
        """
        ...
