from dataclasses import dataclass
from typing import final
from uuid import UUID

from kufar_notifier_bot.application.dtos.query import QueryDTO
from kufar_notifier_bot.application.exceptions import (
    NoActiveSubscriptionError,
    QueryNotFoundError,
)
from kufar_notifier_bot.application.interfaces.mappers import DtoQueryMapperProtocol
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol
from kufar_notifier_bot.domain.entities.query import QueryEntity


async def _assert_active_subscription(uow, user_id: int) -> None:
    """Block edits when the user has neither paid sub nor active trial.

    Without this check an expired user could still mutate their saved
    queries (which has no useful effect — the parser already skips them
    — but it's inconsistent with how create/delete behave).
    """
    user = await uow.users.get(user_id)
    if user is None or user.effective_tier_name() is None:
        raise NoActiveSubscriptionError(
            "Нет активной подписки — редактирование недоступно",
        )


def _replace_query(entity: QueryEntity, **changes: object) -> QueryEntity:
    """Rebuild a frozen ``QueryEntity`` with ``changes`` overriding fields."""
    return QueryEntity(
        id=entity.id,
        user_id=entity.user_id,
        query=changes.get("query", entity.query),  # type: ignore[arg-type]
        category_id=changes.get("category_id", entity.category_id),  # type: ignore[arg-type]
        category_label=changes.get("category_label", entity.category_label),  # type: ignore[arg-type]
        price_min_byn=changes.get("price_min_byn", entity.price_min_byn),  # type: ignore[arg-type]
        price_max_byn=changes.get("price_max_byn", entity.price_max_byn),  # type: ignore[arg-type]
        region_filter=changes.get("region_filter", entity.region_filter),  # type: ignore[arg-type]
        geo_label=changes.get("geo_label", entity.geo_label),  # type: ignore[arg-type]
        title_only=changes.get("title_only", entity.title_only),  # type: ignore[arg-type]
        is_active=changes.get("is_active", entity.is_active),  # type: ignore[arg-type]
        last_parsed_at=entity.last_parsed_at,
        created_at=entity.created_at,
    )


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class UpdateQueryTextUseCase:
    """Replace the free-text part of a query, clearing seen ids."""

    uow: UnitOfWorkProtocol
    query_mapper: DtoQueryMapperProtocol

    async def __call__(
        self,
        *,
        user_id: int,
        query_id: UUID,
        new_text: str,
    ) -> QueryDTO:
        async with self.uow as uow:
            entity = await uow.queries.get(query_id)
            if entity is None or entity.user_id != user_id:
                raise QueryNotFoundError(f"Query {query_id} not found")
            await _assert_active_subscription(uow, user_id)
            updated = _replace_query(entity, query=new_text.strip())
            await uow.queries.save(updated)
            await uow.seen_items.clear_for_query(query_id)
        return self.query_mapper.to_dto(updated)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class SetQueryCategoryUseCase:
    """Set/clear the category filter on a query, clearing seen ids."""

    uow: UnitOfWorkProtocol
    query_mapper: DtoQueryMapperProtocol

    async def __call__(
        self,
        *,
        user_id: int,
        query_id: UUID,
        category_id: int | None,
        category_label: str | None,
    ) -> QueryDTO:
        async with self.uow as uow:
            entity = await uow.queries.get(query_id)
            if entity is None or entity.user_id != user_id:
                raise QueryNotFoundError(f"Query {query_id} not found")
            await _assert_active_subscription(uow, user_id)
            updated = _replace_query(
                entity,
                category_id=category_id,
                category_label=category_label,
            )
            await uow.queries.save(updated)
            await uow.seen_items.clear_for_query(query_id)
        return self.query_mapper.to_dto(updated)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class SetQueryGeoUseCase:
    """Set/clear the geo filter on a query, clearing seen ids."""

    uow: UnitOfWorkProtocol
    query_mapper: DtoQueryMapperProtocol

    async def __call__(
        self,
        *,
        user_id: int,
        query_id: UUID,
        region_filter: str | None,
        geo_label: str | None,
    ) -> QueryDTO:
        async with self.uow as uow:
            entity = await uow.queries.get(query_id)
            if entity is None or entity.user_id != user_id:
                raise QueryNotFoundError(f"Query {query_id} not found")
            await _assert_active_subscription(uow, user_id)
            updated = _replace_query(
                entity,
                region_filter=region_filter,
                geo_label=geo_label,
            )
            await uow.queries.save(updated)
            await uow.seen_items.clear_for_query(query_id)
        return self.query_mapper.to_dto(updated)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class SetQueryActiveUseCase:
    """Toggle the «парсинг включён» flag — pause/resume worker for one query.

    Does NOT clear ``seen_items``: when the user un-pauses, ads already
    in our diff set stay marked as seen, so the next tick only notifies
    about ads posted *after* the pause that are still in the top-200.
    Without this, every un-pause would flood the user with backlog from
    the entire pause window.
    """

    uow: UnitOfWorkProtocol
    query_mapper: DtoQueryMapperProtocol

    async def __call__(
        self,
        *,
        user_id: int,
        query_id: UUID,
        is_active: bool,
    ) -> QueryDTO:
        async with self.uow as uow:
            entity = await uow.queries.get(query_id)
            if entity is None or entity.user_id != user_id:
                raise QueryNotFoundError(f"Query {query_id} not found")
            await _assert_active_subscription(uow, user_id)
            updated = _replace_query(entity, is_active=is_active)
            await uow.queries.save(updated)
        return self.query_mapper.to_dto(updated)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class SetQueryTitleOnlyUseCase:
    """Toggle the «search only in titles» flag, clearing seen ids.

    Same semantics as the other ``SetQuery*`` use cases: clearing
    ``seen_items`` makes the next parser tick a fresh bootstrap so the
    user actually receives results that match the new filter setting.
    """

    uow: UnitOfWorkProtocol
    query_mapper: DtoQueryMapperProtocol

    async def __call__(
        self,
        *,
        user_id: int,
        query_id: UUID,
        title_only: bool,
    ) -> QueryDTO:
        async with self.uow as uow:
            entity = await uow.queries.get(query_id)
            if entity is None or entity.user_id != user_id:
                raise QueryNotFoundError(f"Query {query_id} not found")
            await _assert_active_subscription(uow, user_id)
            updated = _replace_query(entity, title_only=title_only)
            await uow.queries.save(updated)
            await uow.seen_items.clear_for_query(query_id)
        return self.query_mapper.to_dto(updated)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class SetQueryPriceUseCase:
    """Set/clear the price filter on a query, clearing seen ids."""

    uow: UnitOfWorkProtocol
    query_mapper: DtoQueryMapperProtocol

    async def __call__(
        self,
        *,
        user_id: int,
        query_id: UUID,
        price_min_byn: int | None,
        price_max_byn: int | None,
    ) -> QueryDTO:
        async with self.uow as uow:
            entity = await uow.queries.get(query_id)
            if entity is None or entity.user_id != user_id:
                raise QueryNotFoundError(f"Query {query_id} not found")
            await _assert_active_subscription(uow, user_id)
            updated = _replace_query(
                entity,
                price_min_byn=price_min_byn,
                price_max_byn=price_max_byn,
            )
            await uow.queries.save(updated)
            await uow.seen_items.clear_for_query(query_id)
        return self.query_mapper.to_dto(updated)
