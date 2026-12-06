"""Validation primitives.

A validator checks one column and returns a :class:`CheckResult` containing:

* a boolean mask of failing rows (aligned to the DataFrame index),
* a human-readable reason for each failing row,
* a few example values for the UI.

Validators never modify data. Cleaning and validation are intentionally
separate concerns.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pandas as pd

from ..config import Settings


@dataclass
class CheckResult:
    """Outcome of one validation rule on one column."""

    check: str
    column: str
    severity: str
    checked: int
    invalid: int
    reasons: pd.Series
    mask: pd.Series
    examples: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        return f"{self.check} ({self.column})"

    @property
    def pass_rate(self) -> float:
        if self.checked == 0:
            return 1.0
        return (self.checked - self.invalid) / self.checked

    def to_row(self) -> dict[str, object]:
        return {
            "Check": self.check,
            "Column": self.column,
            "Severity": self.severity.title(),
            "Rows checked": self.checked,
            "Invalid": self.invalid,
            "Examples": ", ".join(self.examples),
        }


class BaseValidator(ABC):
    """Base class for a single-value validation rule."""

    check_name: str = "Validation check"
    severity: str = "error"

    def __init__(self, column: str, settings: Settings | None = None) -> None:
        self.column = column
        self.settings = settings or Settings()

    @abstractmethod
    def reason(self, value: object) -> str | None:
        """Return a reason string when *value* is invalid, otherwise ``None``.

        Blank values are normally ignored here; use
        :class:`RequiredFieldValidator` when blanks are errors.
        """

    def validate(self, series: pd.Series) -> CheckResult:
        """Run this rule over an entire column."""
        reasons: list[str | None] = []
        mask: list[bool] = []
        examples: list[str] = []

        for value in series.tolist():
            reason = self.reason(value)
            reasons.append(reason)
            failed = reason is not None
            mask.append(failed)
            if failed and len(examples) < 3:
                examples.append(str(value)[:40])

        reason_series = pd.Series(reasons, index=series.index, dtype=object)
        mask_series = pd.Series(mask, index=series.index, dtype=bool)

        return CheckResult(
            check=self.check_name,
            column=self.column,
            severity=self.severity,
            checked=int(len(series)),
            invalid=int(mask_series.sum()),
            reasons=reason_series,
            mask=mask_series,
            examples=examples,
        )
