import pytest

from kufar_notifier_bot.domain.entities.kufar_item import KufarItemEntity
from kufar_notifier_bot.domain.exceptions import DomainValidationError


def _item(**overrides: object) -> KufarItemEntity:
    defaults: dict[str, object] = {
        "ad_id": 12345,
        "subject": "iPhone 15 Pro",
        "link": "https://www.kufar.by/item/12345",
    }
    defaults.update(overrides)
    return KufarItemEntity(**defaults)  # type: ignore[arg-type]


class TestKufarItemValidation:
    def test_rejects_non_positive_ad_id(self) -> None:
        with pytest.raises(DomainValidationError):
            _item(ad_id=0)
        with pytest.raises(DomainValidationError):
            _item(ad_id=-1)

    def test_rejects_empty_subject(self) -> None:
        with pytest.raises(DomainValidationError):
            _item(subject="")

    def test_rejects_empty_link(self) -> None:
        with pytest.raises(DomainValidationError):
            _item(link="")

    def test_rejects_negative_price(self) -> None:
        with pytest.raises(DomainValidationError):
            _item(price_byn=-100)

    def test_accepts_zero_price(self) -> None:
        item = _item(price_byn=0)
        assert item.price_byn == 0


class TestKufarItemDefaults:
    def test_phone_hidden_defaults_to_true(self) -> None:
        assert _item().phone_hidden is True

    def test_description_defaults_to_none(self) -> None:
        assert _item().description is None

    def test_image_urls_defaults_to_empty_tuple(self) -> None:
        assert _item().image_urls == ()
