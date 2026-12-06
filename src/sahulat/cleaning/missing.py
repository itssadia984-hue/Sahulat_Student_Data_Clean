"""Missing-value handling.

The default is always "leave as is" – a cleaning tool must never silently
invent data. Users choose a strategy per column, preview the impact, then
apply. Row-dropping is unioned across all drop columns so the reported count
is accurate.
"""

from __future__ import annotations

import pandas as pd

from ..core.audit import CleaningAction
from ..utils.data import blank_mask, looks_numeric, parse_number
from .base import CleaningStep, CleanResult

LEAVE = "Leave as is"
DROP = "Drop rows with missing"
MEAN = "Fill with mean"
MEDIAN = "Fill with median"
MODE = "Fill with mode"
ZERO = "Fill with 0"
UNKNOWN = "Fill with 'Unknown'"

FILL_STRATEGIES = {MEAN, MEDIAN, MODE, ZERO, UNKNOWN}


def strategy_options(series: pd.Series) -> list[str]:
    """Strategies that make sense for one column."""
    if looks_numeric(series):
        return [LEAVE, DROP, MEAN, MEDIAN, ZERO, MODE]
    return [LEAVE, DROP, MODE, UNKNOWN]


class MissingValueHandler(CleaningStep):
    """Fill or drop missing cells according to per-column strategies."""

    name = "Handle missing values"
    description = "Fill blanks with a chosen value/statistic, or drop affected rows."

    def preview(
        self,
        df: pd.DataFrame,
        strategies: dict[str, str] | None = None,
        bounds: dict[str, tuple[float, float]] | None = None,
    ) -> int:
        return self._impact(df, strategies or {})["total"]

    def apply(
        self,
        df: pd.DataFrame,
        strategies: dict[str, str] | None = None,
        bounds: dict[str, tuple[float, float]] | None = None,
    ) -> CleanResult:
        strategies = strategies or {}
        bounds = bounds or {}
        clamped: list[str] = []
        work = df.copy(deep=True)
        drop_mask = pd.Series(False, index=df.index, dtype=bool)
        filled_mask = pd.Series(False, index=df.index, dtype=bool)
        filled_cells = 0
        applied: dict[str, str] = {}

        for column, strategy in strategies.items():
            if column not in work.columns or strategy == LEAVE:
                continue

            blank = blank_mask(work[column])
            blank_count = int(blank.sum())
            if blank_count == 0:
                continue

            if strategy == DROP:
                drop_mask = drop_mask | blank
                applied[column] = strategy
                continue

            if strategy == ZERO:
                value: object = 0
            elif strategy == UNKNOWN:
                value = "Unknown"
            elif strategy in (MEAN, MEDIAN):
                numeric = work[column].map(parse_number).dropna()
                if numeric.empty:
                    continue
                value = float(numeric.mean() if strategy == MEAN else numeric.median())
                # A mean of valid and invalid values can land outside the
                # allowed range (e.g. marks 88 and 120). Clamp statistical
                # fills so cleaning never creates a new invalid value.
                if column in bounds:
                    low, high = bounds[column]
                    clamped_value = min(max(value, low), high)
                    if clamped_value != value:
                        clamped.append(column)
                    value = clamped_value
                value = round(value, 2)
            elif strategy == MODE:
                valid = work.loc[~blank, column]
                modes = valid.mode(dropna=True)
                if modes.empty:
                    continue
                value = modes.iloc[0]
            else:  # Unknown strategy – ignore defensively
                continue

            # Cast to object so filling text into a numeric column never
            # triggers a pandas dtype error; values remain numbers in export.
            work[column] = work[column].astype(object)
            work.loc[blank, column] = value
            filled_cells += blank_count
            filled_mask = filled_mask | blank
            applied[column] = strategy

        rows_dropped = int(drop_mask.sum())
        if rows_dropped:
            work = work.loc[~drop_mask].copy(deep=True)

        rows_affected = int(filled_mask.sum()) + rows_dropped
        if rows_affected == 0:
            return CleanResult(
                work,
                CleaningAction(
                    step=self.name,
                    column="Multiple columns",
                    summary="No missing values matched the selected strategies.",
                ),
            )

        parts = []
        if filled_cells:
            parts.append(f"filled {filled_cells:,} missing cells")
        if rows_dropped:
            parts.append(f"dropped {rows_dropped:,} rows")
        if applied:
            parts.append(f"{len(applied)} column(s) changed")

        return CleanResult(
            work,
            CleaningAction(
                step=self.name,
                action="Fill / drop missing values",
                column=", ".join(list(applied)[:3])
                + (f" (+{len(applied) - 3} more)" if len(applied) > 3 else ""),
                rows_affected=rows_affected,
                cells_changed=filled_cells,
                parameters={
                    "strategies": applied,
                    "filled_cells": filled_cells,
                    "rows_dropped": rows_dropped,
                    "clamped_to_range": clamped,
                },
                summary=", ".join(parts) + ".".capitalize()
                if parts
                else "Missing values handled.",
            ),
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _impact(df: pd.DataFrame, strategies: dict[str, str]) -> dict[str, int]:
        total = 0
        for column, strategy in strategies.items():
            if column not in df.columns or strategy == LEAVE:
                continue
            missing = int(blank_mask(df[column]).sum())
            if missing:
                total += missing
        return {"total": total}
