"""Tests for ``RunUserParserCycleUseCase`` — the per-user worker's tick.

Focus areas:
  * Skip cases (no access, blocked, missing tier) — these guard against
    parsing for users who shouldn't get notifications.
  * Per-query elapsed-check — old enough to re-parse?
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from kufar_notifier_bot.application.use_cases.run_user_parser_cycle import (
    RunUserParserCycleUseCase,
)
from kufar_notifier_bot.domain.entities.query import QueryEntity
from kufar_notifier_bot.domain.entities.tier import TierEntity
from kufar_notifier_bot.domain.entities.user import UserEntity
from kufar_notifier_bot.domain.value_objects.user_status import UserStatus


def _user(
    *,
    is_blocked: bool = False,
    paid_until: datetime | None = None,
    tier_name: str | None = None,
) -> UserEntity:
    now = datetime.now(UTC)
    return UserEntity(
        id=42,
        username="alice",
        status=UserStatus(value="user"),
        is_blocked=is_blocked,
        subscription_tier=tier_name,
        subscription_paid_until=paid_until,
        created_at=now - timedelta(days=10),
        updated_at=now,
    )


def _tier(name: str = "PRO+", interval: int = 15) -> TierEntity:
    return TierEntity(
        name=name,
        query_limit=10,
        parse_interval_seconds=interval,
        price_byn=5000,
        sort_order=4,
    )


def _query(*, last_parsed_at: datetime | None = None) -> QueryEntity:
    return QueryEntity(
        id=uuid4(),
        user_id=42,
        query="iphone",
        last_parsed_at=last_parsed_at,
    )


class _StubUoW:
    """Tracks DB calls and reads from preconfigured maps."""

    def __init__(
        self,
        *,
        user: UserEntity | None,
        tier: TierEntity | None,
        queries: list[QueryEntity] | None = None,
    ) -> None:
        self._user = user
        self._tier = tier
        self._queries = queries or []

    async def __aenter__(self) -> "_StubUoW":
        return self

    async def __aexit__(self, *exc: object) -> None:
        pass

    @property
    def users(self) -> "_StubUoW":
        return self

    @property
    def tiers(self) -> "_StubUoW":
        return self

    @property
    def queries(self) -> "_StubUoW":
        return self

    async def get(self, key: Any) -> Any:
        if isinstance(key, str):
            return self._tier if self._tier and self._tier.name == key else None
        return self._user

    async def list_by_user(self, _uid: int) -> list[QueryEntity]:
        return self._queries

    async def set_last_parsed(self, _qid: Any, _at: Any) -> None:
        return


def _use_case(
    uow: _StubUoW,
    *,
    parse_return: list[Any] | None = None,
) -> tuple[RunUserParserCycleUseCase, AsyncMock, AsyncMock]:
    parse_query = AsyncMock(return_value=parse_return or [])
    notifier = MagicMock()
    notifier.notify = AsyncMock()
    query_mapper = MagicMock()
    query_mapper.to_dto = MagicMock(side_effect=lambda q: q)
    return (
        RunUserParserCycleUseCase(
            uow=uow,  # type: ignore[arg-type]
            parse_query=parse_query,
            notifier=notifier,
            query_mapper=query_mapper,
        ),
        parse_query,
        notifier.notify,
    )


class TestSkipConditions:
    """The cycle exits early without touching Kufar / DB writes when
    the user no longer qualifies for parsing.
    """

    async def test_missing_user_skips(self) -> None:
        uow = _StubUoW(user=None, tier=None)
        use_case, parse_query, _notify = _use_case(uow)
        await use_case(user_id=42)
        parse_query.assert_not_called()

    async def test_blocked_user_skips(self) -> None:
        uow = _StubUoW(user=_user(is_blocked=True), tier=_tier())
        use_case, parse_query, _ = _use_case(uow)
        await use_case(user_id=42)
        parse_query.assert_not_called()

    async def test_user_without_active_tier_skips(self) -> None:
        uow = _StubUoW(user=_user(), tier=_tier())
        use_case, parse_query, _ = _use_case(uow)
        await use_case(user_id=42)
        parse_query.assert_not_called()

    async def test_missing_tier_row_skips(self) -> None:
        now = datetime.now(UTC)
        user = _user(
            paid_until=now + timedelta(days=30),
            tier_name="PRO+",
        )
        uow = _StubUoW(user=user, tier=None)
        use_case, parse_query, _ = _use_case(uow)
        await use_case(user_id=42)
        parse_query.assert_not_called()


class TestElapsedCheck:
    """Per-query elapsed-check: even on the worker's tick, individual
    queries whose ``last_parsed_at`` is too fresh get skipped.
    """

    async def test_fresh_query_skipped(self) -> None:
        now = datetime.now(UTC)
        user = _user(
            paid_until=now + timedelta(days=30),
            tier_name="PRO+",
        )
        tier = _tier(name="PRO+", interval=15)
        fresh_query = _query(last_parsed_at=now - timedelta(seconds=2))
        uow = _StubUoW(user=user, tier=tier, queries=[fresh_query])

        use_case, parse_query, _ = _use_case(uow)
        await use_case(user_id=42)

        parse_query.assert_not_called()

    async def test_due_query_parsed(self) -> None:
        now = datetime.now(UTC)
        user = _user(
            paid_until=now + timedelta(days=30),
            tier_name="PRO+",
        )
        tier = _tier(name="PRO+", interval=15)
        due_query = _query(last_parsed_at=now - timedelta(seconds=16))
        uow = _StubUoW(user=user, tier=tier, queries=[due_query])

        use_case, parse_query, _ = _use_case(uow)
        await use_case(user_id=42)

        parse_query.assert_called_once()

    async def test_never_parsed_query_runs(self) -> None:
        now = datetime.now(UTC)
        user = _user(
            paid_until=now + timedelta(days=30),
            tier_name="PRO+",
        )
        tier = _tier(name="PRO+", interval=15)
        uow = _StubUoW(user=user, tier=tier, queries=[_query()])

        use_case, parse_query, _ = _use_case(uow)
        await use_case(user_id=42)

        parse_query.assert_called_once()


class TestNotifyDispatch:
    async def test_notifies_only_when_parse_yielded_items(self) -> None:
        now = datetime.now(UTC)
        user = _user(
            paid_until=now + timedelta(days=30),
            tier_name="PRO+",
        )
        tier = _tier(name="PRO+", interval=15)
        uow = _StubUoW(user=user, tier=tier, queries=[_query()])

        use_case, _parse, notify = _use_case(uow, parse_return=[])
        await use_case(user_id=42)
        notify.assert_not_called()

    async def test_notifier_called_with_query_index_one_based(self) -> None:
        now = datetime.now(UTC)
        user = _user(
            paid_until=now + timedelta(days=30),
            tier_name="PRO+",
        )
        tier = _tier(name="PRO+", interval=15)
        uow = _StubUoW(
            user=user,
            tier=tier,
            queries=[_query(), _query()],
        )
        use_case, _parse, notify = _use_case(uow, parse_return=[object()])
        await use_case(user_id=42)

        assert notify.call_count == 2
        indices = [call.kwargs["query_index"] for call in notify.call_args_list]
        assert indices == [1, 2]
