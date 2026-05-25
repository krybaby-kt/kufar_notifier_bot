from typing import final


@final
class UserNotFoundError(Exception):
    """Raised when a user is not found in the repository."""


@final
class QueryNotFoundError(Exception):
    """Raised when a query is not found in the repository."""


@final
class QueryLimitReachedError(Exception):
    """Raised when a user attempts to create more queries than their plan allows."""


@final
class UserBlockedError(Exception):
    """Raised when a blocked user tries to act."""


@final
class TierNotFoundError(Exception):
    """Raised when a referenced subscription tier doesn't exist."""


@final
class NoActiveSubscriptionError(Exception):
    """Raised when a user has no trial and no paid subscription."""


@final
class QueryCreationRateLimitedError(Exception):
    """Raised when a user tries to create queries faster than their plan allows.

    ``retry_at`` is the wall-clock UTC moment when creation will be allowed
    again (i.e. when the oldest creation in the current rate-limit window
    falls outside of it).
    """

    def __init__(self, retry_at, message: str = "Rate limit exceeded") -> None:
        super().__init__(message)
        self.retry_at = retry_at
