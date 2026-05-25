"""Tests for ``_format_item_caption`` in the notifier.

Pure-function tests: build a KufarItemDTO, run the formatter, assert on
the resulting HTML string. No Bot or Telegram involved.
"""

from datetime import UTC, datetime
from uuid import uuid4

from kufar_notifier_bot.application.dtos.kufar_item import KufarItemDTO
from kufar_notifier_bot.presentation.bot.notifier import _format_item_caption


def _item(**overrides: object) -> KufarItemDTO:
    defaults: dict[str, object] = {
        "ad_id": 12345,
        "subject": "iPhone 15 Pro",
        "link": "https://www.kufar.by/item/12345",
    }
    defaults.update(overrides)
    return KufarItemDTO(**defaults)  # type: ignore[arg-type]


class TestPhoneHiddenRendering:
    """`📞 Скрыт` / `📞 Доступен` driven by ``phone_hidden``."""

    def test_phone_hidden_true_renders_skryt(self) -> None:
        caption = _format_item_caption(_item(phone_hidden=True))
        assert "📞 <b>Скрыт</b>" in caption
        assert "Доступен" not in caption

    def test_phone_hidden_false_renders_dostupen(self) -> None:
        caption = _format_item_caption(_item(phone_hidden=False))
        assert "📞 <b>Доступен</b>" in caption
        assert "Скрыт" not in caption


class TestBlockquoteWrapping:
    def test_meta_block_is_blockquote_wrapped(self) -> None:
        caption = _format_item_caption(
            _item(
                price_byn=55000,
                location="Минск, Центральный",
                phone_hidden=False,
                list_time=datetime(2026, 5, 23, 6, 6, tzinfo=UTC),
            ),
        )
        assert "<blockquote>" in caption
        assert "</blockquote>" in caption
        assert caption.count("<blockquote>") == 1


class TestPriceFormatting:
    def test_whole_byn_renders_without_kopecks(self) -> None:
        caption = _format_item_caption(_item(price_byn=55000))
        assert "550 BYN" in caption
        assert "550.00" not in caption

    def test_fractional_byn_renders_with_two_decimals(self) -> None:
        caption = _format_item_caption(_item(price_byn=55050))
        assert "550.50 BYN" in caption

    def test_zero_price_renders_dogovornaya(self) -> None:
        caption = _format_item_caption(_item(price_byn=0))
        assert "💰 <b>Договорная</b>" in caption


class TestNegotiationFlags:
    def test_negotiable_flag_renders(self) -> None:
        caption = _format_item_caption(_item(price_byn=55000, negotiable=True))
        assert "торг" in caption

    def test_exchange_flag_renders(self) -> None:
        caption = _format_item_caption(
            _item(price_byn=55000, exchange_possible=True),
        )
        assert "обмен" in caption

    def test_negotiable_suppressed_when_price_is_zero(self) -> None:
        caption = _format_item_caption(
            _item(price_byn=0, negotiable=True, exchange_possible=False),
        )
        assert "торг" not in caption

    def test_exchange_still_renders_with_dogovornaya(self) -> None:
        caption = _format_item_caption(
            _item(price_byn=0, exchange_possible=True),
        )
        assert "обмен" in caption


class TestHTMLSafety:
    def test_subject_html_is_escaped(self) -> None:
        caption = _format_item_caption(_item(subject="<script>alert(1)</script>"))
        assert "<script>" not in caption
        assert "&lt;script&gt;" in caption

    def test_description_html_is_escaped(self) -> None:
        caption = _format_item_caption(
            _item(description="<b>not bold</b>", phone_hidden=True),
        )
        assert "<b>not bold</b>" not in caption
        assert "&lt;b&gt;not bold&lt;/b&gt;" in caption


class TestKufarLink:
    def test_link_renders_as_html_anchor(self) -> None:
        caption = _format_item_caption(_item())
        assert '🔗 <a href="https://www.kufar.by/item/12345">' in caption
        assert "Открыть на Kufar</a>" in caption
