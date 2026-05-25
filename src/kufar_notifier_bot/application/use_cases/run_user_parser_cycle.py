from dataclasses import dataclass
from datetime import UTC, datetime
from typing import final

import structlog

from kufar_notifier_bot.application.interfaces.mappers import DtoQueryMapperProtocol
from kufar_notifier_bot.application.interfaces.notifier import (
    ItemNotifierProtocol,
)
from kufar_notifier_bot.application.interfaces.uow import UnitOfWorkProtocol
from kufar_notifier_bot.application.use_cases.parse_query import ParseQueryUseCase

logger = structlog.get_logger(__name__)


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class RunUserParserCycleUseCase:
    """Run one parser pass for *one specific user*.

    Per-user variant of the legacy ``RunParserCycleUseCase``: the
    orchestrator spawns one worker task per user, and that worker calls
    this use case at the user's tier cadence. No iteration across all
    users in the DB — keeps each user's parse cycle short and isolated
    from slow Kufar responses for other users.

    Algorithm (mirrors the old global cycle, scoped down):
      1. Load this user + their queries + tier config.
      2. Skip silently when the user has no active access or is blocked.
      3. Per query, check ``last_parsed_at + tier.parse_interval_seconds``
         against ``now`` (defence-in-depth — worker already sleeps the
         right amount, but a stale ``last_parsed_at`` after a restart
         shouldn't cause an immediate double-parse).
      4. Parse, stamp, notify.
    """

    uow: UnitOfWorkProtocol
    parse_query: ParseQueryUseCase
    notifier: ItemNotifierProtocol
    query_mapper: DtoQueryMapperProtocol

    async def __call__(self, *, user_id: int) -> None:
        now = datetime.now(UTC)
        async with self.uow as uow:
            user = await uow.users.get(user_id)
            if user is None or user.is_blocked:
                return
            tier_name = user.effective_tier_name(now)
            if tier_name is None:
                return
            tier = await uow.tiers.get(tier_name)
            if tier is None:
                logger.warning(
                    "user references missing tier — skipping",
                    user_id=user_id,
                    tier=tier_name,
                )
                return
            queries = await uow.queries.list_by_user(user_id)

        if not queries:
            return

        logger.info(
            "user parser cycle started",
            user_id=user_id,
            tier=tier.name,
            queries=len(queries),
        )
        for idx, q in enumerate(queries, start=1):
            if not q.is_active:
                continue
            if q.last_parsed_at is not None:
                elapsed = (now - q.last_parsed_at).total_seconds()
                if elapsed < tier.parse_interval_seconds - 0.5:
                    continue

            try:
                new_items = await self.parse_query(
                    query_id=q.id,
                    query_text=q.query,
                    query_created_at=q.created_at,
                    category_id=q.category_id,
                    price_min_byn=q.price_min_byn,
                    price_max_byn=q.price_max_byn,
                    region_filter=q.region_filter,
                    title_only=q.title_only,
                )
            except Exception:
                logger.exception(
                    "parse_query failed",
                    query_id=str(q.id),
                    query=q.query,
                )
                continue

            try:
                async with self.uow as stamp_uow:
                    await stamp_uow.queries.set_last_parsed(q.id, now)
            except Exception:
                logger.exception(
                    "set_last_parsed failed",
                    query_id=str(q.id),
                )

            if not new_items:
                continue

            try:
                await self.notifier.notify(
                    user_id=q.user_id,
                    query=self.query_mapper.to_dto(q),
                    items=new_items,
                    query_index=idx,
                )
            except Exception:
                logger.exception(
                    "notifier failed",
                    user_id=q.user_id,
                    query_id=str(q.id),
                )
