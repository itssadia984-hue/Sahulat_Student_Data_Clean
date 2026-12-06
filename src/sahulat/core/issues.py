"""Issue and quality-report value objects.

They are intentionally plain dataclasses so they can be displayed, logged or
exported without any Streamlit dependency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


@dataclass(frozen=True)
class Issue:
    """A single data-quality finding."""

    category: str
    severity: str  # "error" | "warning" | "info"
    column: str
    count: int
    message: str
    suggestion: str

    def to_row(self) -> dict[str, object]:
        return {
            "Category": self.category,
            "Severity": self.severity.title(),
            "Column": self.column,
            "Affected": self.count,
            "Finding": self.message,
            "Suggested action": self.suggestion,
        }


@dataclass
class QualityReport:
    """The combined quality view used by the dashboard."""

    score: float
    breakdown: dict[str, float] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == "warning")

    def to_frame(self) -> pd.DataFrame:
        """Return issues as a display-ready DataFrame."""
        columns = ["Category", "Severity", "Column", "Affected", "Finding", "Suggested action"]
        if not self.issues:
            return pd.DataFrame(columns=columns)
        return pd.DataFrame([issue.to_row() for issue in self.issues], columns=columns)
