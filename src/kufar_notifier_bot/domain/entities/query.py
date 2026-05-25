from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import final
from uuid import UUID, uuid4

from kufar_notifier_bot.domain.exceptions import DomainValidationError


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class QueryEntity:
    """Domain Entity representing a saved Kufar search query."""

    id: UUID = field(default_factory=uuid4)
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

    def __post_init__(self) -> None:
        normalized = self.query.strip()
        if len(normalized) < 2 or len(normalized) > 255:
            raise DomainValidationError(
                "Query must be between 2 and 255 characters",
            )
        if self.user_id <= 0:
            raise DomainValidationError("User ID must be greater than 0")
        if self.price_min_byn is not None and self.price_min_byn < 0:
            raise DomainValidationError("price_min cannot be negative")
        if self.price_max_byn is not None and self.price_max_byn < 0:
            raise DomainValidationError("price_max cannot be negative")
        if (
            self.price_min_byn is not None
            and self.price_max_byn is not None
            and self.price_min_byn > self.price_max_byn
        ):
            raise DomainValidationError(
                "price_min cannot exceed price_max",
            )
        if self.category_id is not None and self.category_id <= 0:
            raise DomainValidationError("category_id must be positive")
        if self.region_filter is not None and not self.region_filter.strip():
            raise DomainValidationError("region_filter cannot be empty string")
