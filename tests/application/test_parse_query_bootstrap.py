"""Tests for ``ParseQueryUseCase`` — especially the bootstrap window
behavior that determines what fires for a brand-new query.
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from kufar_notifier_bot.application.use_cases.parse_query import ParseQueryUseCase
from kufar_notifier_bot.domain.entities.kufar_item import KufarItemEntity


def _make_item(*, ad_id: int, list_time: datetime | None) -> KufarItemEntity:
    return KufarItemEntity(
        ad_id=ad_id,
        subject=f"Item {ad_id}",
        link=f"https://www.kufar.by/item/{ad_id}",
        list_time=list_time,
    )


class _StubUoW:
    """In-memory stand-in for the UoW that ParseQueryUseCase opens.

    Tracks ``seen_items.add_many`` calls so tests can assert that newly
    fetched ad_ids are persisted regardless of bootstrap filtering.
    """

    def __init__(self, seen: set[int] | None = None) -> None:
        self.seen = seen or set()
        self.added: list[int] = []

    async def __aenter__(self) -> "_StubUoW":
        return self

    async def __aexit__(self, *exc: object) -> None:
        pass

    @property
    def seen_items(self) -> "_StubUoW":
        return self

    async def list_ids_for_query(self, _qid: Any) -> set[int]:
        return self.seen

    async def add_many(self, _qid: Any, ids: list[int]) -> None:
        self.added.extend(ids)


@pytest.fixture
def use_case_factory() -> Any:
    """Build a ParseQueryUseCase with the given fetched items + UoW."""

    def _build(*, fetched: list[KufarItemEntity], uow: _StubUoW) -> ParseQueryUseCase:
        api_client = MagicMock()
        api_client.search = AsyncMock(return_value=fetched)
        api_client.get_item_details = AsyncMock(
            return_value=MagicMock(description=None, phone_hidden=True),
        )
        item_mapper = MagicMock()
        item_mapper.to_dto = MagicMock(side_effect=lambda e: e)
        return ParseQueryUseCase(
            uow=uow,  # type: ignore[arg-type]
            api_client=api_client,
            item_mapper=item_mapper,
        )

    return _build


class TestBootstrapWindow:
    """On the first parse for a query (``seen_items`` empty), only ads
    posted on/after ``query.created_at - bootstrap_grace`` are notified.
    """

    async def test_bootstrap_filters_out_old_ads(
        self,
        use_case_factory: Any,
    ) -> None:
        query_created = datetime(2026, 5, 23, 12, 0, tzinfo=UTC)
        too_old = query_created - timedelta(minutes=30)
        in_window = query_created - timedelta(minutes=2)
        fetched = [
            _make_item(ad_id=1, list_time=too_old),
            _make_item(ad_id=2, list_time=in_window),
        ]
        uow = _StubUoW(seen=set())
        use_case = use_case_factory(fetched=fetched, uow=uow)

        result = await use_case(
            query_id=uuid4(),
            query_text="iphone",
            query_created_at=query_created,
        )

        assert len(result) == 1
        assert result[0].ad_id == 2

    async def test_bootstrap_still_persists_all_seen_ids(
        self,
        use_case_factory: Any,
    ) -> None:
        query_created = datetime(2026, 5, 23, 12, 0, tzinfo=UTC)
        too_old = query_created - timedelta(hours=1)
        fetched = [
            _make_item(ad_id=10, list_time=too_old),
            _make_item(ad_id=11, list_time=too_old),
        ]
        uow = _StubUoW(seen=set())
        use_case = use_case_factory(fetched=fetched, uow=uow)

        await use_case(
            query_id=uuid4(),
            query_text="iphone",
            query_created_at=query_created,
        )

        assert set(uow.added) == {10, 11}


class TestNonBootstrapTick:
    """Once ``seen_items`` is populated, the bootstrap filter is OFF
    and any not-yet-seen ad notifies regardless of its age.
    """

    async def test_old_new_ad_still_notifies_on_subsequent_tick(
        self,
        use_case_factory: Any,
    ) -> None:
        query_created = datetime(2026, 5, 23, 12, 0, tzinfo=UTC)
        very_old_but_unseen = query_created - timedelta(days=3)
        fetched = [_make_item(ad_id=99, list_time=very_old_but_unseen)]
        uow = _StubUoW(seen={1, 2, 3})
        use_case = use_case_factory(fetched=fetched, uow=uow)

        result = await use_case(
            query_id=uuid4(),
            query_text="iphone",
            query_created_at=query_created,
        )

        assert len(result) == 1
        assert result[0].ad_id == 99

    async def test_already_seen_ads_excluded(
        self,
        use_case_factory: Any,
    ) -> None:
        query_created = datetime(2026, 5, 23, 12, 0, tzinfo=UTC)
        fetched = [
            _make_item(ad_id=1, list_time=query_created),
            _make_item(ad_id=2, list_time=query_created),
        ]
        uow = _StubUoW(seen={1})
        use_case = use_case_factory(fetched=fetched, uow=uow)

        result = await use_case(
            query_id=uuid4(),
            query_text="iphone",
            query_created_at=query_created,
        )

        assert [item.ad_id for item in result] == [2]


class TestEmptyFetch:
    async def test_returns_empty_when_kufar_returned_nothing(
        self,
        use_case_factory: Any,
    ) -> None:
        use_case = use_case_factory(fetched=[], uow=_StubUoW())
        result = await use_case(
            query_id=uuid4(),
            query_text="iphone",
            query_created_at=datetime.now(UTC),
        )
        assert result == []
