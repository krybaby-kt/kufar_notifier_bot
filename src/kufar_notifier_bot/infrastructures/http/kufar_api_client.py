import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, final

from curl_cffi.requests import AsyncSession
import structlog

from kufar_notifier_bot.application.interfaces.ad_details_cache import (
    AdDetailsCacheProtocol,
)
from kufar_notifier_bot.application.interfaces.kufar_api import (
    KufarApiClientProtocol,
    KufarCategoryBucket,
    KufarCountApiClientProtocol,
    KufarGeoApiClientProtocol,
    KufarGeoNode,
    KufarItemDetails,
)
from kufar_notifier_bot.domain.entities.kufar_item import KufarItemEntity
from kufar_notifier_bot.domain.exceptions import DomainValidationError

logger = structlog.get_logger(__name__)

_IMPERSONATE = "chrome110"


@final
@dataclass(slots=True, kw_only=True)
class KufarApiClient(KufarApiClientProtocol):
    """Search the Kufar listing API.

    Only the truly user-facing filters are sent: ``cat``, ``prc``, ``query``.
    Anti-features like ``mle/mlr/cmp/pos/ppd/ppr/prn`` are intentionally
    dropped — they make the result set narrower than what the user usually
    wants. The bot does free-text + category + price, that's it.

    One ``AsyncSession`` is held for the lifetime of this client (DI scope
    is APP, so it persists across the entire bot run). Reusing the session
    keeps the TLS connection pool warm — saves a TLS handshake +
    chrome110 fingerprint setup (~50–150 ms) on every request after the
    first. Never explicitly closed — the OS reclaims it on process exit.
    """

    base_url: str = "https://api.kufar.by/search-api/v2/search/rendered-paginated"
    item_base_url: str = "https://api.kufar.by/search-api/v2/item"
    timeout: float = 15.0
    max_size: int = 200
    ad_cache: AdDetailsCacheProtocol | None = None
    max_concurrent_requests: int = 100
    _session: AsyncSession | None = field(default=None, init=False, repr=False)
    _semaphore: asyncio.Semaphore | None = field(default=None, init=False, repr=False)

    def _get_session(self) -> AsyncSession:
        if self._session is None:
            self._session = AsyncSession()
        return self._session

    def _get_semaphore(self) -> asyncio.Semaphore:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.max_concurrent_requests)
        return self._semaphore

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
    ) -> list[KufarItemEntity]:
        params: dict[str, str] = {
            "lang": "ru",
            "query": query,
            "size": str(min(size, self.max_size)),
            "sort": "lst.d",
        }
        if category_id is not None:
            params["cat"] = str(category_id)
        if price_min_byn is not None or price_max_byn is not None:
            lo = price_min_byn if price_min_byn is not None else 0
            hi = price_max_byn if price_max_byn is not None else 999_999_99
            params["prc"] = f"r:{lo},{hi}"
        if region_filter:
            params["rgn"] = region_filter
        if title_only:
            params["ot"] = "1"

        try:
            session = self._get_session()
            async with self._get_semaphore():
                response = await session.get(
                    self.base_url,
                    params=params,
                    timeout=self.timeout,
                    impersonate=_IMPERSONATE,
                )
            response.raise_for_status()
            payload = response.json()
        except Exception:
            logger.exception("kufar API request failed", query=query)
            return []

        ads = payload.get("ads") or []
        items: list[KufarItemEntity] = []
        for raw in ads:
            entity = self._parse_item(raw)
            if entity is not None:
                items.append(entity)
        return items

    async def get_item_details(self, ad_id: int) -> KufarItemDetails:
        if self.ad_cache is not None:
            cached = await self.ad_cache.get(ad_id)
            if cached is not None:
                return cached

        rendered_url = f"{self.item_base_url}/{ad_id}/rendered"
        body: str | None = None
        phone_hidden = True
        try:
            session = self._get_session()
            async with self._get_semaphore():
                response = await session.get(
                    rendered_url,
                    timeout=self.timeout,
                    impersonate=_IMPERSONATE,
                )
            if response.status_code == 200:
                payload = response.json()
                result = payload.get("result") or {}
                raw_body = result.get("body")
                if isinstance(raw_body, str) and raw_body.strip():
                    body = raw_body.strip()
                ph = result.get("phone_hidden")
                if isinstance(ph, bool):
                    phone_hidden = ph
        except Exception:
            logger.exception("kufar /rendered request failed", ad_id=ad_id)
            return KufarItemDetails(description=None, phone_hidden=True)

        result = KufarItemDetails(description=body, phone_hidden=phone_hidden)
        if self.ad_cache is not None:
            await self.ad_cache.set(ad_id, result)
        return result

    @staticmethod
    def _parse_item(raw: dict[str, Any]) -> KufarItemEntity | None:
        try:
            ad_id = int(raw["ad_id"])
            subject = str(raw.get("subject") or "").strip()
            link = str(raw.get("ad_link") or "").strip()
            if not link and ad_id:
                link = f"https://www.kufar.by/item/{ad_id}"

            price_raw = raw.get("price_byn")
            price_byn = int(price_raw) if price_raw not in (None, "") else None

            list_time_raw = raw.get("list_time")
            list_time = _parse_iso_datetime(list_time_raw) if list_time_raw else None

            image_urls = _extract_image_urls(raw.get("images") or [])
            ad_parameters = raw.get("ad_parameters") or []
            negotiable, exchange_possible = _extract_flags(ad_parameters)
            location = _extract_location(ad_parameters)

            ph_raw = raw.get("phone_hidden")
            phone_hidden = ph_raw if isinstance(ph_raw, bool) else True

            return KufarItemEntity(
                ad_id=ad_id,
                subject=subject,
                link=link,
                price_byn=price_byn,
                list_time=list_time,
                image_urls=image_urls,
                negotiable=negotiable,
                exchange_possible=exchange_possible,
                location=location,
                phone_hidden=phone_hidden,
            )
        except (KeyError, ValueError, TypeError, DomainValidationError):
            logger.warning("skipping malformed Kufar ad", ad_id=raw.get("ad_id"))
            return None


@final
@dataclass(slots=True, kw_only=True)
class KufarGeoApiClient(KufarGeoApiClientProtocol):
    """Fetches the Belarus geo tree from Kufar's geocoder service.

    Probing shows the search API accepts ``rgn`` (region 1..7) for oblast
    filters and ``ar`` (globally unique area id) for city/district filters.
    ``ar`` works on its own — ``rgn`` is redundant when ``ar`` is set —
    but we surface both because some users will only narrow to oblast.
    """

    base_url: str = "https://api.kufar.by/yandex-geocoder/static/regions"
    timeout: float = 15.0
    _session: AsyncSession | None = field(default=None, init=False, repr=False)

    def _get_session(self) -> AsyncSession:
        if self._session is None:
            self._session = AsyncSession()
        return self._session

    async def list_regions(self) -> list[KufarGeoNode]:
        try:
            session = self._get_session()
            response = await session.get(
                self.base_url,
                timeout=self.timeout,
                impersonate=_IMPERSONATE,
            )
            response.raise_for_status()
            raw_nodes = response.json()
        except Exception:
            logger.exception("kufar geo request failed")
            return []
        out: list[KufarGeoNode] = []
        for raw in raw_nodes or []:
            try:
                node = _parse_geo_node(raw)
            except (KeyError, ValueError, TypeError):
                continue
            if node is not None:
                out.append(node)
        return out


def _parse_geo_node(raw: dict[str, Any]) -> KufarGeoNode | None:
    node_id_raw = raw.get("id")
    if node_id_raw is None:
        return None
    node_id = int(node_id_raw)
    pid_raw = raw.get("pid")
    parent_id = int(pid_raw) if pid_raw not in (None, "", "0") else None
    labels = raw.get("labels") or {}
    label = str(labels.get("ru") or labels.get("by") or "").strip()
    if not label:
        return None
    region_raw = raw.get("region")
    region_code = int(region_raw) if region_raw not in (None, "") else None
    area_raw = raw.get("area")
    area_code = int(area_raw) if area_raw not in (None, "") else None
    return KufarGeoNode(
        id=node_id,
        parent_id=parent_id,
        label=label,
        type=str(raw.get("type") or ""),
        region_code=region_code,
        area_code=area_code,
    )


@final
@dataclass(slots=True, kw_only=True)
class KufarCountApiClient(KufarCountApiClientProtocol):
    """Fetch per-category counts for a free-text query.

    Used by the create-query FSM to offer the user inline-category buttons:
    only categories where there's at least one matching ad are shown.
    """

    base_url: str = "https://api.kufar.by/search-api/v2/info/count/rendered"
    timeout: float = 15.0
    _session: AsyncSession | None = field(default=None, init=False, repr=False)

    def _get_session(self) -> AsyncSession:
        if self._session is None:
            self._session = AsyncSession()
        return self._session

    async def count_by_category(
        self,
        query: str,
        *,
        limit: int | None = None,
    ) -> list[KufarCategoryBucket]:
        params = {"lang": "ru", "query": query}
        try:
            session = self._get_session()
            response = await session.get(
                self.base_url,
                params=params,
                timeout=self.timeout,
                impersonate=_IMPERSONATE,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception:
            logger.exception("kufar count API request failed", query=query)
            return []

        buckets_raw = (payload.get("result") or {}).get("buckets") or []
        sliced = buckets_raw if limit is None else buckets_raw[:limit]
        out: list[KufarCategoryBucket] = []
        for b in sliced:
            try:
                cat = b["category"]
                parent = b.get("parent") or {}
                parent_id = int(parent["id"]) if parent.get("id") else None
                parent_label = (
                    str(parent.get("labels", {}).get("ru"))
                    if parent.get("labels")
                    else None
                )
                out.append(
                    KufarCategoryBucket(
                        category_id=int(cat["id"]),
                        label=str(cat["labels"]["ru"]),
                        count=int(b.get("count") or 0),
                        parent_id=parent_id,
                        parent_label=parent_label,
                    ),
                )
            except (KeyError, ValueError, TypeError):
                continue
        group_max: dict[int | None, int] = {}
        for b in out:
            key = b.parent_id
            if b.count > group_max.get(key, -1):
                group_max[key] = b.count
        out.sort(
            key=lambda b: (
                b.parent_id is None,
                -group_max.get(b.parent_id, 0),
                b.parent_id or 0,
                -b.count,
            ),
        )
        return out


def _parse_iso_datetime(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def _extract_location(ad_parameters: list[dict[str, Any]]) -> str | None:
    """Read the per-ad ``rgn``/``ar`` labels into one display string.

    Examples produced:
      «Минск, Московский»  (city + district)
      «Брестская обл., Кобрин»  (oblast + city — «область» → «обл.»)
      «Минск»  (region only)
      None  (nothing useful found)
    """
    rgn_label = ar_label = None
    for p in ad_parameters:
        if p.get("pu") == "rgn":
            v = p.get("vl")
            if isinstance(v, str) and v.strip():
                rgn_label = v.strip().replace("область", "обл.")
        elif p.get("pu") == "ar":
            v = p.get("vl")
            if isinstance(v, str) and v.strip():
                ar_label = v.strip()
    if rgn_label and ar_label:
        return f"{rgn_label}, {ar_label}"
    return rgn_label or ar_label


def _extract_flags(ad_parameters: list[dict[str, Any]]) -> tuple[bool, bool]:
    """Pull (negotiable, exchange_possible) out of the ``ad_parameters`` array.

    Kufar encodes them as:
      * ``pu='auai'`` with ``v=='2'`` → «Возможен торг» (negotiable)
      * ``pu='pse'`` with ``v is True`` → «Возможен обмен»
    """
    negotiable = False
    exchange = False
    for p in ad_parameters:
        pu = p.get("pu")
        v = p.get("v")
        if pu == "auai" and str(v) == "2":
            negotiable = True
        elif pu == "pse" and v is True:
            exchange = True
    return negotiable, exchange


def _extract_image_urls(images: list[dict[str, Any]]) -> tuple[str, ...]:
    """Build CDN URLs for every image of an ad (max 10 for a Telegram album)."""
    urls: list[str] = []
    for img in images[:10]:
        path = img.get("path")
        if not path:
            continue
        storage = img.get("media_storage") or "rms"
        base = (
            "https://rms.kufar.by/v1/list_thumbs_2x"
            if storage == "rms"
            else "https://yams.kufar.by/v1/list_thumbs_2x"
        )
        urls.append(f"{base}/{path}")
    return tuple(urls)
