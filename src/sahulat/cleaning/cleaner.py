"""Facade that composes the individual cleaning steps.

The UI holds one ``DataCleaner`` and calls its small, intention-revealing
methods. The individual steps remain independently testable.
"""

from __future__ import annotations

import pandas as pd

from .base import CleanResult
from .duplicates import DuplicateHandler
from .missing import MissingValueHandler
from .text import TextOptions, TextStandardizer, WhitespaceCleaner


class DataCleaner:
    """Entry point for all cleaning operations."""

    def __init__(self) -> None:
        self.whitespace = WhitespaceCleaner()
        self.text = TextStandardizer()
        self.missing = MissingValueHandler()
        self.duplicates = DuplicateHandler()

    def clean_whitespace(
        self, df: pd.DataFrame, columns: list[str] | None = None
    ) -> CleanResult:
        return self.whitespace.apply(df, columns=columns)

    def standardize_text(
        self, df: pd.DataFrame, options: TextOptions | None = None
    ) -> CleanResult:
        return self.text.apply(df, options=options)

    def handle_missing(
        self,
        df: pd.DataFrame,
        strategies: dict[str, str],
        bounds: dict[str, tuple[float, float]] | None = None,
    ) -> CleanResult:
        return self.missing.apply(df, strategies=strategies, bounds=bounds)

    def remove_duplicates(
        self,
        df: pd.DataFrame,
        subset: list[str] | None = None,
        keep: str = "first",
    ) -> CleanResult:
        return self.duplicates.apply(df, subset=subset, keep=keep)

    # ------------------------------------------------------------------
    # Convenience builders used by the UI
    # ------------------------------------------------------------------
    @staticmethod
    def build_text_options(
        schema_map: dict[str, str],
        clean_whitespace: bool = True,
        standardize_names: bool = True,
        lowercase_emails: bool = True,
        standardize_categories: bool = True,
    ) -> TextOptions:
        """Create :class:`TextOptions` from the canonical schema mapping."""
        return TextOptions(
            clean_whitespace=clean_whitespace,
            standardize_names=standardize_names,
            lowercase_emails=lowercase_emails,
            standardize_categories=standardize_categories,
            name_column=schema_map.get("name"),
            email_column=schema_map.get("email"),
            gender_column=schema_map.get("gender"),
            section_column=schema_map.get("section"),
        )
