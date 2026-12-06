"""Required-field validation."""

from __future__ import annotations

from ..utils.data import is_blank
from .base import BaseValidator


class RequiredFieldValidator(BaseValidator):
    """Flag blank values in a column that must always be present."""

    check_name = "Required field"
    severity = "error"

    def reason(self, value: object) -> str | None:
        return "is required but blank" if is_blank(value) else None
