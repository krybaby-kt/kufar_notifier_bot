from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import final
from uuid import UUID


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class QueryDTO:
    """Application DTO for transferring query data between layers."""

    id: UUID
    user_id: int
    query: str
    category_id: int | None = None
    category_label: str | None = None
    price_min_byn: int | None = None
    price_max_byn: int | None = None
    region_filter: str | None = None
    geo_label: str | None = None
    title_only: bool = False
    is_active: bool = True
    last_parsed_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
