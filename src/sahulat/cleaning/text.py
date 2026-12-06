"""Text cleaning: whitespace, case and categorical consistency."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd

from ..core.audit import CleaningAction
from ..utils.text import clean_text
from .base import CleaningStep, CleanResult
from .names import NameStandardizer


def _is_text_series(series: pd.Series) -> bool:
    return series.dtype == object or pd.api.types.is_string_dtype(series.dtype)


def text_columns(df: pd.DataFrame) -> list[str]:
    """Column names that contain text-like values."""
    return [str(column) for column in df.columns if _is_text_series(df[column])]


class WhitespaceCleaner(CleaningStep):
    """Remove leading/trailing spaces, collapse inner runs, drop invisible chars."""

    name = "Clean extra spaces"
    description = "Trims text, collapses repeated spaces and removes invisible characters."

    def preview(self, df: pd.DataFrame, columns: list[str] | None = None) -> int:
        total = 0
        for column in self._targets(df, columns):
            original = df[column]
            cleaned = original.map(clean_text)
            total += int((original.notna() & (cleaned != original)).sum())
        return total

    def apply(self, df: pd.DataFrame, columns: list[str] | None = None) -> CleanResult:
        work = df.copy(deep=True)
        row_mask = pd.Series(False, index=df.index, dtype=bool)
        changed_columns: list[str] = []
        cells = 0

        for column in self._targets(df, columns):
            original = work[column]
            cleaned = original.map(clean_text)
            changed = original.notna() & (cleaned != original)
            if bool(changed.any()):
                work[column] = cleaned
                row_mask = row_mask | changed
                changed_columns.append(column)
                cells += int(changed.sum())

        if cells == 0:
            return CleanResult(
                work,
                CleaningAction(
                    step=self.name,
                    column="Text columns",
                    summary="No extra spaces were found.",
                ),
            )

        label = ", ".join(changed_columns[:3])
        if len(changed_columns) > 3:
            label += f" (+{len(changed_columns) - 3} more)"

        return CleanResult(
            work,
            CleaningAction(
                step=self.name,
                action="Trim / collapse whitespace",
                column=label,
                rows_affected=int(row_mask.sum()),
                cells_changed=cells,
                parameters={"columns": changed_columns, "cells_changed": cells},
                summary=f"Cleaned {cells:,} cells in {len(changed_columns)} column(s).",
            ),
        )

    @staticmethod
    def _targets(df: pd.DataFrame, columns: list[str] | None) -> list[str]:
        if columns:
            return [column for column in columns if column in df.columns]
        return text_columns(df)


class CategoryMapper:
    """Map common category spellings to one canonical value."""

    GENDER_MAP = {
        "m": "Male",
        "male": "Male",
        "man": "Male",
        "boy": "Male",
        "f": "Female",
        "female": "Female",
        "woman": "Female",
        "girl": "Female",
        "o": "Other",
        "other": "Other",
        "nonbinary": "Other",
        "nonbinaryperson": "Other",
        "transgender": "Other",
    }

    def canonical_gender(self, value: object) -> object:
        if not isinstance(value, str):
            return value
        text = clean_text(value)
        if not text:
            return text
        key = "".join(ch for ch in text.lower() if ch.isalnum())
        return self.GENDER_MAP.get(key, text)

    def canonical_section(self, value: object) -> object:
        if not isinstance(value, str):
            return value
        text = clean_text(value)
        if not text:
            return text
        return text.upper() if len(text) <= 2 else text.title()


@dataclass
class TextOptions:
    """Which text-standardisation actions the user selected."""

    clean_whitespace: bool = True
    standardize_names: bool = True
    lowercase_emails: bool = True
    standardize_categories: bool = True
    name_column: str | None = None
    email_column: str | None = None
    gender_column: str | None = None
    section_column: str | None = None


class TextStandardizer(CleaningStep):
    """Compose whitespace cleaning, name casing, email case and categories."""

    name = "Standardize text"
    description = "Normalises name casing, email case, gender values and sections."

    def __init__(self) -> None:
        self.names = NameStandardizer()
        self.categories = CategoryMapper()

    def preview(self, df: pd.DataFrame, options: TextOptions | None = None) -> int:
        _, counts, _ = self._transform(df, options or TextOptions())
        return int(sum(counts.values()))

    def apply(self, df: pd.DataFrame, options: TextOptions | None = None) -> CleanResult:
        options = options or TextOptions()
        work, counts, row_mask = self._transform(df, options)
        total = int(sum(counts.values()))
        changed_columns = [
            label
            for label, count in counts.items()
            if count
        ]

        if total == 0:
            return CleanResult(
                work,
                CleaningAction(
                    step=self.name,
                    column="Multiple columns",
                    summary="Text was already consistent.",
                ),
            )

        summary_parts = []
        if counts["whitespace_cells"]:
            summary_parts.append(f"{counts['whitespace_cells']:,} whitespace fixes")
        if counts["name_cells"]:
            summary_parts.append(f"{counts['name_cells']:,} names standardized")
        if counts["email_cells"]:
            summary_parts.append(f"{counts['email_cells']:,} emails lower-cased")
        if counts["category_cells"]:
            summary_parts.append(f"{counts['category_cells']:,} category values unified")

        return CleanResult(
            work,
            CleaningAction(
                step=self.name,
                action="Normalize text",
                column=", ".join(changed_columns),
                rows_affected=int(row_mask.sum()),
                cells_changed=total,
                parameters={
                    **counts,
                    "options": asdict(options),
                    "whitespace_cells": counts["whitespace_cells"],
                    "names_fixed": counts["name_cells"],
                },
                summary="; ".join(summary_parts) + ".",
            ),
        )

    # ------------------------------------------------------------------
    # Internal pipeline
    # ------------------------------------------------------------------
    def _transform(
        self, df: pd.DataFrame, options: TextOptions
    ) -> tuple[pd.DataFrame, dict[str, int], pd.Series]:
        work = df.copy(deep=True)
        counts = {
            "whitespace_cells": 0,
            "name_cells": 0,
            "email_cells": 0,
            "category_cells": 0,
        }
        row_mask = pd.Series(False, index=df.index, dtype=bool)

        def apply_to(column: str | None, func: object, counter: str) -> None:
            nonlocal row_mask
            if not column or column not in work.columns:
                return
            original = work[column]
            mapped = original.map(func)
            changed = original.notna() & (mapped != original)
            if bool(changed.any()):
                work[column] = mapped
                row_mask = row_mask | changed
                counts[counter] += int(changed.sum())

        if options.clean_whitespace:
            for column in text_columns(work):
                apply_to(column, clean_text, "whitespace_cells")

        if options.standardize_names:
            apply_to(options.name_column, self.names.standardize, "name_cells")

        if options.lowercase_emails:
            apply_to(options.email_column, self._normalise_email, "email_cells")

        if options.standardize_categories:
            apply_to(options.gender_column, self.categories.canonical_gender, "category_cells")
            apply_to(options.section_column, self.categories.canonical_section, "category_cells")

        return work, counts, row_mask

    @staticmethod
    def _normalise_email(value: object) -> object:
        if not isinstance(value, str):
            return value
        return clean_text(value).lower()
