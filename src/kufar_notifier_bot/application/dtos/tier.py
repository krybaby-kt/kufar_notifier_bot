from dataclasses import dataclass
from typing import final


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class TierDTO:
    name: str
    query_limit: int
    parse_interval_seconds: int
    price_byn: int
    sort_order: int = 0
