"""Duplicate detection and removal."""

from __future__ import annotations

import pandas as pd

from ..core.audit import CleaningAction
from .base import CleaningStep, CleanResult


class DuplicateHandler(CleaningStep):
    """Detect and remove exact or key-based duplicate rows.

    ``subset=None`` means "all columns". Choosing a subset (for example
    ``student_id`` or ``name + email``) lets the user remove logical
    duplicates that are not byte-for-byte identical.
    """

    name = "Remove duplicates"
    description = "Removes rows that duplicate earlier rows on the chosen key columns."

    def detect(self, df: pd.DataFrame, subset: list[str] | None = None) -> int:
        """Number of rows that would be removed with ``keep='first'``."""
        columns = self._clean_subset(df, subset)
        try:
            return int(df.duplicated(subset=columns or None).sum())
        except (TypeError, ValueError):
            return 0

    def preview(
        self,
        df: pd.DataFrame,
        subset: list[str] | None = None,
        keep: str = "first",
    ) -> int:
        columns = self._clean_subset(df, subset)
        try:
            return int(df.duplicated(subset=columns or None, keep=keep).sum())
        except (TypeError, ValueError):
            return 0

    def apply(
        self,
        df: pd.DataFrame,
        subset: list[str] | None = None,
        keep: str = "first",
    ) -> CleanResult:
        columns = self._clean_subset(df, subset)
        keep = keep if keep in ("first", "last") else "first"
        before = len(df)

        try:
            cleaned = df.drop_duplicates(subset=columns or None, keep=keep)
        except (TypeError, ValueError):
            # Unhashable cell values: fall back to a string representation so
            # the operation still works instead of crashing the app.
            comparable = df.astype(str)
            mask = comparable.duplicated(subset=columns or None, keep=keep)
            cleaned = df.loc[~mask]

        removed = int(before - len(cleaned))
        label = ", ".join(columns) if columns else "All columns"

        if removed == 0:
            return CleanResult(
                cleaned,
                CleaningAction(
                    step=self.name,
                    column=label,
                    summary="No duplicates were found for this key.",
                ),
            )

        return CleanResult(
            cleaned,
            CleaningAction(
                step=self.name,
                action=f"Drop duplicates (keep {keep})",
                column=label,
                rows_affected=removed,
                parameters={"subset": columns or "all columns", "keep": keep},
                summary=f"Removed {removed:,} duplicate row(s) using {label}.",
            ),
        )

    @staticmethod
    def _clean_subset(df: pd.DataFrame, subset: list[str] | None) -> list[str]:
        if not subset:
            return []
        return [column for column in subset if column in df.columns]
