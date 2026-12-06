"""CSV and Excel exporters.

The Excel workbook contains four sheets:

* ``Clean_Data``      – the cleaned dataset,
* ``Invalid_Records`` – rows that failed validation, with reasons,
* ``Cleaning_Log``    – every cleaning action that was applied,
* ``Summary``         – before/after metrics.
"""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ..errors import ExportError


class DataExporter:
    """Turn DataFrames into downloadable bytes."""

    def __init__(self) -> None:
        """Create a stateless exporter (safe to reuse across sessions)."""

    def to_csv(self, df: pd.DataFrame) -> bytes:
        """Export as UTF-8-with-BOM CSV so Excel opens it correctly."""
        try:
            return df.to_csv(index=False).encode("utf-8-sig")
        except Exception as exc:  # noqa: BLE001
            raise ExportError("The cleaned dataset could not be converted to CSV.") from exc

    def to_excel(
        self,
        clean_df: pd.DataFrame,
        invalid_df: pd.DataFrame,
        audit_df: pd.DataFrame,
        summary_df: pd.DataFrame,
    ) -> bytes:
        """Build a formatted multi-sheet Excel workbook in memory."""
        buffer = io.BytesIO()
        sheets = {
            "Clean_Data": clean_df,
            "Invalid_Records": invalid_df,
            "Cleaning_Log": audit_df,
            "Summary": summary_df,
        }

        try:
            with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
                for name, frame in sheets.items():
                    frame.to_excel(writer, sheet_name=name, index=False)
                    worksheet = writer.sheets[name]
                    self._style_sheet(worksheet, frame)
            return buffer.getvalue()
        except Exception as exc:  # noqa: BLE001
            raise ExportError("The Excel workbook could not be created.") from exc

    def summary_frame(
        self,
        before: Any,
        after: Any,
        quality_before: float,
        quality_after: float,
        stats: dict[str, int],
        invalid_count: int,
        invalid_before: int | None = None,
    ) -> pd.DataFrame:
        """A four-column before/after comparison table."""
        original_invalid: object = (
            "not checked" if invalid_before is None else invalid_before
        )
        rows = [
            ("Rows", before.rows, after.rows),
            ("Columns", before.columns, after.columns),
            ("Missing cells", before.missing_cells, after.missing_cells),
            ("Duplicate rows", before.duplicate_rows, after.duplicate_rows),
            ("Formatting issues", before.formatting_issues, after.formatting_issues),
            ("Invalid records", original_invalid, invalid_count),
            ("Quality score", quality_before, quality_after),
        ]
        table = [
            {
                "Metric": label,
                "Original": self._display_value(original),
                "Cleaned": self._display_value(cleaned),
                "Change": self._display_value(self._change(original, cleaned)),
            }
            for label, original, cleaned in rows
        ]

        action_rows = [
            ("Duplicates removed", stats.get("duplicates_removed", 0)),
            ("Missing values filled", stats.get("missing_filled", 0)),
            ("Rows dropped for missing values", stats.get("rows_dropped", 0)),
            ("Whitespace fixes", stats.get("whitespace_fixed", 0)),
            ("Names standardized", stats.get("names_fixed", 0)),
        ]
        table.extend(
            {
                "Metric": label,
                "Original": "—",
                "Cleaned": self._display_value(value),
                "Change": "—",
            }
            for label, value in action_rows
        )
        return pd.DataFrame(table, columns=["Metric", "Original", "Cleaned", "Change"])

    def filename(self, source_name: str, extension: str) -> str:
        """Return a safe download name such as ``students_cleaned.xlsx``."""
        stem = Path(source_name or "sahulat").stem
        stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "sahulat"
        return f"{stem}_cleaned.{extension.lstrip('.')}"

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _change(original: object, cleaned: object) -> object:
        if isinstance(original, (int, float)) and isinstance(cleaned, (int, float)):
            difference = cleaned - original
            return difference if difference else "—"
        return "—"

    @staticmethod
    def _display_value(value: object) -> str:
        """Format summary values for a human-readable table."""
        if isinstance(value, bool):
            return "Yes" if value else "No"
        if isinstance(value, int):
            return f"{value:,}"
        if isinstance(value, float):
            return f"{value:,.1f}"
        return str(value)

    @staticmethod
    def _style_sheet(worksheet: Any, frame: pd.DataFrame) -> None:
        worksheet.freeze_panes = "A2"
        if worksheet.max_row > 1 and worksheet.max_column > 0:
            worksheet.auto_filter.ref = worksheet.dimensions

        header_fill = PatternFill("solid", fgColor="0F766E")
        header_font = Font(color="FFFFFF", bold=True)
        for cell in worksheet[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(vertical="center")

        for index, column in enumerate(frame.columns, start=1):
            header_length = len(str(column))
            sample = frame[column].head(100).astype(str)
            content_length = int(sample.str.len().max()) if len(sample) else 0
            width = min(max(12, header_length + 2, content_length + 2), 45)
            worksheet.column_dimensions[get_column_letter(index)].width = width
