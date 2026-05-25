from dataclasses import dataclass, field
from datetime import datetime
from typing import final

from kufar_notifier_bot.domain.exceptions import DomainValidationError


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class KufarItemEntity:
    """A single ad parsed from a Kufar search response.

    The price is stored in BYN kopecks (the API's native unit). ``None``
    means the seller hasn't published a price.
    """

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

    def __post_init__(self) -> None:
        if self.ad_id <= 0:
            raise DomainValidationError("ad_id must be positive")
        if not self.subject:
            raise DomainValidationError("subject must not be empty")
        if not self.link:
            raise DomainValidationError("link must not be empty")
        if self.price_byn is not None and self.price_byn < 0:
            raise DomainValidationError("price_byn cannot be negative")
