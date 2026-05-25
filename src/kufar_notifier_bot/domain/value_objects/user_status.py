from dataclasses import dataclass
from typing import ClassVar, final

from kufar_notifier_bot.domain.exceptions import InvalidUserStatusException


@final
@dataclass(frozen=True, slots=True, kw_only=True, order=True)
class UserStatus:
    """Value object representing a user status.

    Ensures that the status value is one of the predefined allowed values.
    """

    _allowed_values: ClassVar[set[str]] = {
        "user",
        "admin",
    }
    value: str

    def __post_init__(self) -> None:
        """Validates the user status value after initialization.

        Raises:
            InvalidUserStatusException: If the provided status value is not allowed.
        """
        if self.value not in self._allowed_values:
            raise InvalidUserStatusException(f"Invalid user status: {self.value}")

    def __str__(self) -> str:
        """Returns the string representation of the user status."""
        return self.value
