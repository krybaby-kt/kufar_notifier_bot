from dataclasses import dataclass
from typing import ClassVar, final

from kufar_notifier_bot.domain.exceptions import InvalidSubscriptionDurationException


@final
@dataclass(frozen=True, slots=True, kw_only=True)
class SubscriptionDuration:
    """Value object representing a subscription duration in days.

    Only the predefined plan durations (7, 14, 30) are accepted, matching
    the admin grant_subscription command options.
    """

    _allowed_values: ClassVar[set[int]] = {7, 14, 30}
    days: int

    def __post_init__(self) -> None:
        if self.days not in self._allowed_values:
            raise InvalidSubscriptionDurationException(
                f"Invalid subscription duration: {self.days} days. "
                f"Allowed: {sorted(self._allowed_values)}",
            )

    def __int__(self) -> int:
        return self.days
