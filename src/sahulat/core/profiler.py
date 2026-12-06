"""Dataset profiling: shape, dtypes, missing values, duplicates, whitespace."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from ..utils.data import blank_mask, parse_number
from ..utils.text import clean_text


@dataclass
class ColumnProfile:
    """Facts about one column."""

    name: str
    dtype: str
    non_null: int
    missing: int
    missing_pct: float
    unique: int
    whitespace_issues: int
    minimum: float | None = None
    maximum: float | None = None
    mean: float | None = None
    sample: str = ""


@dataclass
class DatasetProfile:
    """An immutable snapshot of dataset facts (the DataFrame is not stored)."""

    rows: int
    columns: int
    column_names: tuple[str, ...]
    dtypes: dict[str, str]
    missing_cells: int
    missing_pct: float
    duplicate_rows: int
    formatting_issues: int
    non_null_cells: int
    memory_kb: float
    column_profiles: list[ColumnProfile] = field(default_factory=list)

    def missing_frame(self) -> pd.DataFrame:
        """Per-column missing-value report."""
        rows = [
            {
                "Column": col.name,
                "Data type": col.dtype,
                "Missing": col.missing,
                "Missing %": round(col.missing_pct, 1),
                "Non-null": col.non_null,
            }
            for col in self.column_profiles
        ]
        return pd.DataFrame(rows, columns=["Column", "Data type", "Missing", "Missing %", "Non-null"])

    def dtype_frame(self) -> pd.DataFrame:
        """Per-column structure report."""
        rows = [
            {
                "Column": col.name,
                "Data type": col.dtype,
                "Non-null": col.non_null,
                "Missing": col.missing,
                "Unique": col.unique,
                "Sample": col.sample,
            }
            for col in self.column_profiles
        ]
        return pd.DataFrame(
            rows, columns=["Column", "Data type", "Non-null", "Missing", "Unique", "Sample"]
        )

    def summary(self) -> dict[str, float]:
        return {
            "rows": self.rows,
            "columns": self.columns,
            "missing_cells": self.missing_cells,
            "duplicate_rows": self.duplicate_rows,
            "formatting_issues": self.formatting_issues,
            "memory_kb": self.memory_kb,
        }


class Profiler:
    """Build a :class:`DatasetProfile` from a DataFrame."""

    def profile(self, df: pd.DataFrame) -> DatasetProfile:
        rows = int(len(df))
        columns = int(df.shape[1])
        total_cells = rows * columns

        profiles: list[ColumnProfile] = []
        missing_cells = 0
        formatting_issues = 0
        non_null_cells = 0

        for column in df.columns:
            series = df[column]
            missing = int(blank_mask(series).sum())
            non_null = rows - missing
            whitespace = self._whitespace_issues(series)
            minimum, maximum, mean = self._numeric_stats(series, missing)

            missing_cells += missing
            non_null_cells += non_null
            formatting_issues += whitespace

            profiles.append(
                ColumnProfile(
                    name=str(column),
                    dtype=str(series.dtype),
                    non_null=non_null,
                    missing=missing,
                    missing_pct=(missing / rows * 100.0) if rows else 0.0,
                    unique=self._unique_count(series),
                    whitespace_issues=whitespace,
                    minimum=minimum,
                    maximum=maximum,
                    mean=mean,
                    sample=self._sample(series),
                )
            )

        try:
            duplicate_rows = int(df.duplicated().sum())
        except (TypeError, ValueError):
            duplicate_rows = 0

        missing_pct = (missing_cells / total_cells * 100.0) if total_cells else 0.0
        memory_kb = round(float(df.memory_usage(deep=True).sum()) / 1024.0, 1)

        return DatasetProfile(
            rows=rows,
            columns=columns,
            column_names=tuple(str(c) for c in df.columns),
            dtypes={str(c): str(df[c].dtype) for c in df.columns},
            missing_cells=missing_cells,
            missing_pct=missing_pct,
            duplicate_rows=duplicate_rows,
            formatting_issues=formatting_issues,
            non_null_cells=non_null_cells,
            memory_kb=memory_kb,
            column_profiles=profiles,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _unique_count(series: pd.Series) -> int:
        try:
            return int(series.nunique(dropna=True))
        except TypeError:
            return 0

    @staticmethod
    def _sample(series: pd.Series) -> str:
        for value in series:
            if value is None:
                continue
            try:
                if pd.isna(value):
                    continue
            except (TypeError, ValueError):
                pass
            text = str(value).strip()
            if text:
                return text[:80]
        return ""

    @staticmethod
    def _whitespace_issues(series: pd.Series) -> int:
        """Count text cells that differ from their whitespace-cleaned form."""
        if series.dtype != object and not pd.api.types.is_string_dtype(series.dtype):
            return 0
        try:
            cleaned = series.map(clean_text)
            changed = series.notna() & (cleaned != series)
            return int(changed.sum())
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def _numeric_stats(
        series: pd.Series, missing: int
    ) -> tuple[float | None, float | None, float | None]:
        non_blank = len(series) - missing
        if non_blank <= 0:
            return None, None, None
        parsed = series.map(parse_number)
        parsed = parsed[parsed.notna()]
        if parsed.empty:
            return None, None, None
        return (
            round(float(parsed.min()), 2),
            round(float(parsed.max()), 2),
            round(float(parsed.mean()), 2),
        )
