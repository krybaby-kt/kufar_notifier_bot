from abc import abstractmethod
from dataclasses import dataclass
from typing import Protocol, final

from kufar_notifier_bot.domain.entities.kufar_item import KufarItemEntity


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class KufarCategoryBucket:
    """A category bucket from the `info/count/rendered` endpoint."""

    category_id: int
    label: str
    count: int
    parent_id: int | None = None
    parent_label: str | None = None


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class KufarItemDetails:
    """Per-ad details fetched from ``/item/{id}/rendered``.

    ``description`` is the long body text — ``None`` when /rendered
    failed or the ad has none. ``phone_hidden`` is Kufar's own flag:
    True = seller chose «звонок через сайт» (we render «Скрыт»),
    False = phone is visible in the Kufar app («Доступен»). We don't
    fetch the actual number — the /phone endpoint requires a fragile
    JWT auth that dies frequently.
    """

    description: str | None
    phone_hidden: bool


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class KufarGeoNode:
    """One node of the Kufar geo tree (country → oblast → city/district).

    ``region_code`` and ``area_code`` are the values fed to the search API
    as ``rgn`` and ``ar``; ``None`` means «no filter at this level».
    The country root has both as None (search all of Belarus).
    """

    id: int
    parent_id: int | None
    label: str
    type: str
    region_code: int | None
    area_code: int | None


class KufarApiClientProtocol(Protocol):
    """Client for the public Kufar search API.

    Filters: ``category_id`` (cat), ``price_min/max_byn`` (prc),
    ``region_code`` (rgn) and ``area_code`` (ar). All other narrowing
    flags are intentionally omitted.
    """

    @abstractmethod
    async def search(
        self,
        query: str,
        *,
        category_id: int | None = None,
        price_min_byn: int | None = None,
        price_max_byn: int | None = None,
        region_filter: str | None = None,
        title_only: bool = False,
        size: int = 200,
    ) -> list[KufarItemEntity]: ...

    @abstractmethod
    async def get_item_details(self, ad_id: int) -> KufarItemDetails:
        """Fetch description + phone_hidden flag for one ad via /rendered.

        Returns ``KufarItemDetails`` with ``phone_hidden=True`` and
        ``description=None`` when /rendered itself failed (network
        error or non-200).
        """
        ...


class KufarGeoApiClientProtocol(Protocol):
    """Client for ``/yandex-geocoder/static/regions`` — the geo tree of Belarus."""

    @abstractmethod
    async def list_regions(self) -> list[KufarGeoNode]: ...


class KufarCountApiClientProtocol(Protocol):
    """Client for the Kufar /info/count/rendered endpoint.

    Returns the list of categories where the given free-text query has
    matches, with their counts. Used in the bot's create-query FSM so
    we can present an inline category picker dynamically.
    """

    @abstractmethod
    async def count_by_category(
        self,
        query: str,
        *,
        limit: int | None = None,
    ) -> list[KufarCategoryBucket]: ...
