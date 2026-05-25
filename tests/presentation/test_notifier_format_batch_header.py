"""Tests for ``_format_batch_header`` in the notifier."""

from uuid import uuid4

from kufar_notifier_bot.application.dtos.query import QueryDTO
from kufar_notifier_bot.presentation.bot.notifier import _format_batch_header


def _query(**overrides: object) -> QueryDTO:
    defaults: dict[str, object] = {
        "id": uuid4(),
        "user_id": 1,
        "query": "iphone",
    }
    defaults.update(overrides)
    return QueryDTO(**defaults)  # type: ignore[arg-type]


class TestAlwaysShowsAllFilters:
    """All four filter lines render even when the user set nothing —
    the user sees the full query state, not a partial summary.
    """

    def test_empty_query_shows_all_defaults(self) -> None:
        header = _format_batch_header(_query(), items_count=3)
        assert "📂 <b>любая</b>" in header
        assert "💰 <b>не задана</b>" in header
        assert "📍 <b>Вся Беларусь</b>" in header

    def test_partial_filters_fill_in_remaining_defaults(self) -> None:
        header = _format_batch_header(
            _query(category_label="Мобильные телефоны"),
            items_count=1,
        )
        assert "📂 <b>Мобильные телефоны</b>" in header
        assert "💰 <b>не задана</b>" in header
        assert "📍 <b>Вся Беларусь</b>" in header


class TestPriceFormatting:
    def test_both_bounds_renders_range(self) -> None:
        header = _format_batch_header(
            _query(price_min_byn=10000, price_max_byn=50000),
            items_count=1,
        )
        assert "100–500 BYN" in header

    def test_only_min_renders_ot(self) -> None:
        header = _format_batch_header(_query(price_min_byn=10000), items_count=1)
        assert "от 100 BYN" in header

    def test_only_max_renders_do(self) -> None:
        header = _format_batch_header(_query(price_max_byn=50000), items_count=1)
        assert "до 500 BYN" in header


class TestQueryIndex:
    def test_renders_query_index_when_provided(self) -> None:
        header = _format_batch_header(_query(), items_count=1, query_index=3)
        assert "🔢 <b>Запрос #3</b>" in header

    def test_omits_query_index_when_none(self) -> None:
        header = _format_batch_header(_query(), items_count=1, query_index=None)
        assert "🔢" not in header
        assert "Запрос #" not in header


class TestHeaderLine:
    def test_items_count_in_header(self) -> None:
        header = _format_batch_header(_query(query="iphone"), items_count=7)
        assert "<b>7</b> новых" in header
        assert "<code>iphone</code>" in header

    def test_query_text_html_escaped(self) -> None:
        header = _format_batch_header(_query(query="<b>x</b>"), items_count=1)
        assert "<code><b>x</b></code>" not in header
        assert "&lt;b&gt;x&lt;/b&gt;" in header
