from dataclasses import dataclass
from typing import final

from kufar_notifier_bot.domain.exceptions import DomainValidationError


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class TierEntity:
    """Configuration of one subscription plan: VIP / VIP+ / PRO / PRO+.

    ``price_byn`` is stored in копейках (1 BYN = 100 копеек) to match how
    Kufar stores prices on the wire — keeps the unit consistent across the
    whole app.
    """

    name: str
    query_limit: int
    parse_interval_seconds: int
    price_byn: int
    sort_order: int = 0

    def __post_init__(self) -> None:
        if not self.name or len(self.name) > 16:
            raise DomainValidationError("Tier name must be 1..16 chars")
        if self.query_limit < 1:
            raise DomainValidationError("query_limit must be >= 1")
        if self.parse_interval_seconds < 15:
            raise DomainValidationError(
                "parse_interval_seconds must be >= 15 (parser loop cadence)",
            )
        if self.price_byn < 0:
            raise DomainValidationError("price_byn cannot be negative")
