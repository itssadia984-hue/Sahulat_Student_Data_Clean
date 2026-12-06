"""Quality scoring.

The score is advisory: 100 means "no structural problems detected", 0 means
"almost every cell has a problem". It is deliberately simple and transparent
so users can understand what moved the number.
"""

from __future__ import annotations

from ..config import Settings
from .profiler import DatasetProfile


class QualityScorer:
    """Convert profile facts into a 0–100 score plus a deduction breakdown."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def score(
        self,
        profile: DatasetProfile,
        schema_coverage: float = 1.0,
        invalid_ratio: float = 0.0,
    ) -> tuple[float, dict[str, float]]:
        """Return ``(score, deductions)``.

        ``deductions`` explains exactly how many points each problem cost.
        """
        weights = self.settings.quality_weights
        total_cells = max(profile.rows * profile.columns, 1)

        missing_ratio = profile.missing_cells / total_cells
        duplicate_ratio = profile.duplicate_rows / max(profile.rows, 1)
        formatting_ratio = profile.formatting_issues / max(profile.non_null_cells, 1)

        ratios = {
            "Missing values": (missing_ratio, weights["missing"]),
            "Duplicate rows": (duplicate_ratio, weights["duplicates"]),
            "Invalid records": (invalid_ratio, weights["validation"]),
            "Formatting": (formatting_ratio, weights["formatting"]),
            "Schema": (1.0 - max(0.0, min(schema_coverage, 1.0)), weights["schema"]),
        }

        deductions: dict[str, float] = {}
        for label, (ratio, weight) in ratios.items():
            deductions[label] = round(weight * max(0.0, min(ratio, 1.0)), 2)

        score = 100.0 - sum(deductions.values())
        return round(max(0.0, min(100.0, score)), 1), deductions
