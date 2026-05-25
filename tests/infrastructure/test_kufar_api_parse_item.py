"""Regression tests for ``KufarApiClient._parse_item``.

The recent bug: items past position 30 in the search response defaulted
to ``phone_hidden=True`` because the parser ignored the search-response
field. These tests pin the fix so it doesn't regress.
"""

from kufar_notifier_bot.infrastructures.http.kufar_api_client import KufarApiClient


def _raw_ad(**overrides: object) -> dict[str, object]:
    """Build a minimal valid raw Kufar ad payload."""
    defaults: dict[str, object] = {
        "ad_id": 1069940780,
        "subject": "Vivo iQOO Z10R",
        "ad_link": "https://www.kufar.by/item/1069940780",
        "price_byn": "55000",
        "list_time": "2026-05-23T06:06:00Z",
        "images": [],
        "ad_parameters": [],
        "phone_hidden": False,
    }
    defaults.update(overrides)
    return defaults


class TestParseItemPhoneHidden:
    def test_phone_hidden_false_passes_through(self) -> None:
        entity = KufarApiClient._parse_item(_raw_ad(phone_hidden=False))
        assert entity is not None
        assert entity.phone_hidden is False

    def test_phone_hidden_true_passes_through(self) -> None:
        entity = KufarApiClient._parse_item(_raw_ad(phone_hidden=True))
        assert entity is not None
        assert entity.phone_hidden is True

    def test_missing_phone_hidden_defaults_to_true(self) -> None:
        raw = _raw_ad()
        del raw["phone_hidden"]
        entity = KufarApiClient._parse_item(raw)
        assert entity is not None
        assert entity.phone_hidden is True

    def test_non_bool_phone_hidden_defaults_to_true(self) -> None:
        entity = KufarApiClient._parse_item(_raw_ad(phone_hidden="false"))
        assert entity is not None
        assert entity.phone_hidden is True


class TestParseItemBasicFields:
    def test_extracts_ad_id_subject_link(self) -> None:
        entity = KufarApiClient._parse_item(_raw_ad())
        assert entity is not None
        assert entity.ad_id == 1069940780
        assert entity.subject == "Vivo iQOO Z10R"
        assert entity.link == "https://www.kufar.by/item/1069940780"

    def test_fills_link_when_missing(self) -> None:
        raw = _raw_ad(ad_id=12345)
        raw["ad_link"] = ""
        entity = KufarApiClient._parse_item(raw)
        assert entity is not None
        assert entity.link == "https://www.kufar.by/item/12345"

    def test_parses_price_byn(self) -> None:
        entity = KufarApiClient._parse_item(_raw_ad(price_byn="123400"))
        assert entity is not None
        assert entity.price_byn == 123400

    def test_treats_empty_price_as_none(self) -> None:
        entity = KufarApiClient._parse_item(_raw_ad(price_byn=""))
        assert entity is not None
        assert entity.price_byn is None

    def test_returns_none_on_missing_ad_id(self) -> None:
        raw = _raw_ad()
        del raw["ad_id"]
        assert KufarApiClient._parse_item(raw) is None

    def test_returns_none_on_invalid_ad_id(self) -> None:
        assert KufarApiClient._parse_item(_raw_ad(ad_id=0, subject="x")) is None
