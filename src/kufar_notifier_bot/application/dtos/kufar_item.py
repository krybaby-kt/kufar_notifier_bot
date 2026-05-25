from dataclasses import dataclass, field
from datetime import datetime
from typing import final


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class KufarItemDTO:
    ad_id: int
    subject: str
    link: str
    price_byn: int | None = None
    list_time: datetime | None = None
    image_urls: tuple[str, ...] = field(default_factory=tuple)
    description: str | None = None
    negotiable: bool = False
    exchange_possible: bool = False
    location: str | None = None
    phone_hidden: bool = True
