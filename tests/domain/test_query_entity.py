import pytest

from kufar_notifier_bot.domain.entities.query import QueryEntity
from kufar_notifier_bot.domain.exceptions import DomainValidationError


def _query(**overrides: object) -> QueryEntity:
    defaults: dict[str, object] = {
        "user_id": 1,
        "query": "iphone",
    }
    defaults.update(overrides)
    return QueryEntity(**defaults)  # type: ignore[arg-type]


class TestQueryValidation:
    def test_query_text_too_short_rejected(self) -> None:
        with pytest.raises(DomainValidationError):
            _query(query="a")

    def test_query_text_too_long_rejected(self) -> None:
        with pytest.raises(DomainValidationError):
            _query(query="x" * 256)

    def test_negative_user_id_rejected(self) -> None:
        with pytest.raises(DomainValidationError):
            _query(user_id=-1)

    def test_negative_price_min_rejected(self) -> None:
        with pytest.raises(DomainValidationError):
            _query(price_min_byn=-100)

    def test_min_greater_than_max_rejected(self) -> None:
        with pytest.raises(DomainValidationError):
            _query(price_min_byn=50000, price_max_byn=10000)

    def test_min_equal_max_accepted(self) -> None:
        q = _query(price_min_byn=100000, price_max_byn=100000)
        assert q.price_min_byn == q.price_max_byn

    def test_only_min_or_only_max_accepted(self) -> None:
        _query(price_min_byn=50000)
        _query(price_max_byn=200000)

    def test_blank_region_filter_rejected(self) -> None:
        with pytest.raises(DomainValidationError):
            _query(region_filter="   ")

    def test_none_region_filter_accepted(self) -> None:
        q = _query(region_filter=None)
        assert q.region_filter is None


class TestRegionFilterFormats:
    def test_single_region_accepted(self) -> None:
        q = _query(region_filter="1")
        assert q.region_filter == "1"

    def test_or_syntax_accepted(self) -> None:
        q = _query(region_filter="v.or:5,7")
        assert q.region_filter == "v.or:5,7"
