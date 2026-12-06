"""Marks validation."""

from __future__ import annotations

from ..utils.data import is_blank, parse_number
from .base import BaseValidator


class MarksValidator(BaseValidator):
    """Marks must be numeric and inside the configured range."""

    check_name = "Marks"

    def reason(self, value: object) -> str | None:
        if is_blank(value):
            return None

        number = parse_number(value)
        if number is None:
            return "is not a number"

        minimum = self.settings.marks_min
        maximum = self.settings.marks_max
        if not (minimum <= number <= maximum):
            return f"must be between {_fmt(minimum)} and {_fmt(maximum)}"
        return None


def _fmt(number: float) -> str:
    return str(int(number)) if float(number).is_integer() else str(number)
