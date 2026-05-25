from typing import final


@final
class InvalidUserStatusException(Exception):
    """Raised when an invalid user status is provided."""


@final
class InvalidSubscriptionDurationException(Exception):
    """Raised when an invalid subscription duration is provided."""


@final
class DomainValidationError(Exception):
    """Raised when domain entity validation fails."""
