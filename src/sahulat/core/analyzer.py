"""Read-only analysis facade.

``DataAnalyzer`` composes the profiler and quality scorer. The UI talks to
this class instead of calling pandas directly, which keeps presentation and
business logic separate.
"""

from __future__ import annotations

import pandas as pd

from ..config import Settings
from ..schema import StudentSchema
from .issues import Issue, QualityReport
from .profiler import DatasetProfile, Profiler
from .quality import QualityScorer


class DataAnalyzer:
    """Answers questions about a dataset without changing it."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.profiler = Profiler()
        self.scorer = QualityScorer(settings)

    # ------------------------------------------------------------------
    # Profile / reports
    # ------------------------------------------------------------------
    def profile(self, df: pd.DataFrame) -> DatasetProfile:
        """Return shape, dtype, missing-value and duplicate facts."""
        return self.profiler.profile(df)

    def missing_report(self, df: pd.DataFrame) -> pd.DataFrame:
        """Per-column missing-value table."""
        return self.profile(df).missing_frame()

    def dtype_report(self, df: pd.DataFrame) -> pd.DataFrame:
        """Per-column structure table."""
        return self.profile(df).dtype_frame()

    # ------------------------------------------------------------------
    # Duplicates
    # ------------------------------------------------------------------
    def duplicate_count(self, df: pd.DataFrame, subset: list[str] | None = None) -> int:
        """Number of duplicate rows (all columns by default)."""
        columns = self._clean_subset(df, subset)
        try:
            return int(df.duplicated(subset=columns or None).sum())
        except (TypeError, ValueError):
            return 0

    def duplicate_groups(self, df: pd.DataFrame, subset: list[str] | None = None) -> pd.DataFrame:
        """Return duplicate rows with a ``Duplicate Group`` column."""
        columns = self._clean_subset(df, subset)
        try:
            duplicates = df[df.duplicated(subset=columns or None, keep=False)].copy()
        except (TypeError, ValueError):
            return pd.DataFrame(columns=["Duplicate Group", *df.columns])

        if duplicates.empty:
            empty = duplicates.copy()
            empty.insert(0, "Duplicate Group", pd.Series(dtype="int64"))
            return empty

        groups = duplicates.groupby(columns or list(df.columns), dropna=False).ngroup() + 1
        duplicates.insert(0, "Duplicate Group", groups.astype("int64"))
        return duplicates.sort_values("Duplicate Group", kind="stable")

    # ------------------------------------------------------------------
    # Quality
    # ------------------------------------------------------------------
    def quality_report(
        self,
        df: pd.DataFrame,
        schema: StudentSchema,
        schema_map: dict[str, str] | None = None,
        validation: object | None = None,
    ) -> QualityReport:
        """Combine structural findings and validation errors into one score."""
        profile = self.profile(df)
        coverage = schema.coverage(df.columns)
        invalid_count = int(getattr(validation, "invalid_count", 0)) if validation is not None else 0
        invalid_ratio = invalid_count / profile.rows if profile.rows else 0.0

        score, breakdown = self.scorer.score(profile, coverage, invalid_ratio)
        issues: list[Issue] = []

        missing_required = schema.missing_required(df.columns)
        if missing_required:
            issues.append(
                Issue(
                    category="Schema",
                    severity="error",
                    column="—",
                    count=len(missing_required),
                    message="Required columns were not found: " + ", ".join(missing_required),
                    suggestion="Rename the columns to a recognised heading or add the missing data.",
                )
            )

        incomplete = [col for col in profile.column_profiles if col.missing > 0]
        if profile.missing_cells:
            issues.append(
                Issue(
                    category="Missing values",
                    severity="warning",
                    column=f"{len(incomplete)} column(s)",
                    count=profile.missing_cells,
                    message=f"{profile.missing_cells:,} cells are blank or missing.",
                    suggestion="Use the Cleaning tab to fill or drop them per column.",
                )
            )

        if profile.duplicate_rows:
            issues.append(
                Issue(
                    category="Duplicates",
                    severity="warning",
                    column="All columns",
                    count=profile.duplicate_rows,
                    message=f"{profile.duplicate_rows:,} duplicate row(s) detected.",
                    suggestion="Review the duplicate groups before removing them.",
                )
            )

        if profile.formatting_issues:
            issues.append(
                Issue(
                    category="Formatting",
                    severity="warning",
                    column="Text columns",
                    count=profile.formatting_issues,
                    message=f"{profile.formatting_issues:,} cells contain extra or invisible spaces.",
                    suggestion="Run 'Clean extra spaces' and 'Standardize text' in the Cleaning tab.",
                )
            )

        if validation is not None:
            for check in getattr(validation, "error_checks", []):
                if not check.invalid:
                    continue
                issues.append(
                    Issue(
                        category="Validation",
                        severity="error",
                        column=check.column,
                        count=int(check.invalid),
                        message=f"{check.invalid:,} record(s) failed {check.check}.",
                        suggestion="Open the Validation tab and review the invalid records.",
                    )
                )

        return QualityReport(score=score, breakdown=breakdown, issues=issues)

    @staticmethod
    def _clean_subset(df: pd.DataFrame, subset: list[str] | None) -> list[str]:
        if not subset:
            return []
        return [column for column in subset if column in df.columns]
