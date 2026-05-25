from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import final

from kufar_notifier_bot.application.dtos.query import QueryDTO
from kufar_notifier_bot.application.exceptions import (
    NoActiveSubscriptionError,
    QueryCreationRateLimitedError,
    QueryLimitReachedError,
    TierNotFoundError,
    UserBlockedError,
    UserNotFoundError,
)
from kufar_notifier_bot.application.interfaces.mappers import DtoQueryMapperProtocol
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol
from kufar_notifier_bot.domain.entities.query import QueryEntity

_RATE_LIMIT_WINDOW = timedelta(minutes=5)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class CreateQueryUseCase:
    """Persist a new Kufar search query.

    Enforces:
      * the active subscription/trial (no access ⇒ ``NoActiveSubscriptionError``)
      * the *current* per-tier query limit (``QueryLimitReachedError``)
      * a sliding-window rate limit on creations within the last 5 minutes
        that survives ``delete + recreate`` cycles
        (``QueryCreationRateLimitedError``)
    """

    uow: UnitOfWorkProtocol
    query_mapper: DtoQueryMapperProtocol

    async def __call__(
        self,
        *,
        user_id: int,
        query: str,
        category_id: int | None = None,
        category_label: str | None = None,
        price_min_byn: int | None = None,
        price_max_byn: int | None = None,
        region_filter: str | None = None,
        geo_label: str | None = None,
        title_only: bool = False,
    ) -> QueryDTO:
        async with self.uow as uow:
            user = await uow.users.get(user_id)
            if user is None:
                raise UserNotFoundError(f"User {user_id} not found")
            if user.is_blocked:
                raise UserBlockedError(f"User {user_id} is blocked")

            tier_name = user.effective_tier_name()
            if tier_name is None:
                raise NoActiveSubscriptionError(
                    "Нет активной подписки и триал-период истёк",
                )
            tier = await uow.tiers.get(tier_name)
            if tier is None:
                raise TierNotFoundError(f"Tier {tier_name!r} not found")

            current = await uow.queries.count_by_user(user_id)
            if current >= tier.query_limit:
                raise QueryLimitReachedError(
                    f"Query limit reached: {current}/{tier.query_limit}",
                )

            now = datetime.now(UTC)
            window_start = now - _RATE_LIMIT_WINDOW
            recent_creations = await uow.creation_log.count_since(
                user_id,
                window_start,
            )
            if recent_creations >= tier.query_limit:
                oldest = await uow.creation_log.oldest_since(
                    user_id,
                    window_start,
                )
                retry_at = (oldest or now) + _RATE_LIMIT_WINDOW
                raise QueryCreationRateLimitedError(
                    retry_at=retry_at,
                    message=(
                        f"Rate limit: {recent_creations} creations in last "
                        f"{_RATE_LIMIT_WINDOW.total_seconds() / 60:.0f} min "
                        f"(limit {tier.query_limit})"
                    ),
                )

            entity = QueryEntity(
                user_id=user_id,
                query=query.strip(),
                category_id=category_id,
                category_label=category_label,
                price_min_byn=price_min_byn,
                price_max_byn=price_max_byn,
                region_filter=region_filter,
                geo_label=geo_label,
                title_only=title_only,
            )
            await uow.queries.add(entity)
            await uow.creation_log.add(user_id)
        return self.query_mapper.to_dto(entity)
