"""Age validation."""

from __future__ import annotations

from ..utils.data import is_blank, parse_number
from .base import BaseValidator


class AgeValidator(BaseValidator):
    """Age must be a whole number inside the configured range."""

    check_name = "Age"

    def reason(self, value: object) -> str | None:
        if is_blank(value):
            return None

        number = parse_number(value)
        if number is None:
            return "is not a number"
        if abs(number - round(number)) > 1e-9:
            return "is not a whole number"

        minimum = self.settings.age_min
        maximum = self.settings.age_max
        if not (minimum <= number <= maximum):
            return f"must be between {minimum} and {maximum}"
        return None
