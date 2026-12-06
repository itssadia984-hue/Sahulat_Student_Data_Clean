"""Export tab: download the cleaned dataset as CSV or Excel."""

from __future__ import annotations

from typing import Any

from pathlib import Path

import streamlit as st

from ...errors import SahulatError
from .. import components


def render(repo: Any) -> None:
    """Render download options and a final preview."""
    if not components.require_dataset(repo):
        return

    dataset = repo.dataset
    validation = repo.ensure_validation()

    components.section(
        "Export the cleaned data",
        "Download only after checking the validation and comparison tabs.",
        "📥",
    )

    components.kpi_row(
        [
            ("Rows", components.format_int(dataset.rows), "in the cleaned file"),
            ("Columns", components.format_int(dataset.columns), "preserved fields"),
            ("Actions applied", components.format_int(len(dataset.audit)), "logged in the workbook"),
            (
                "Invalid records",
                components.format_int(validation.invalid_count) if validation else "—",
                "included in the Excel workbook",
            ),
        ]
    )

    if validation is not None and validation.invalid_count:
        st.warning(
            f"{validation.invalid_count:,} invalid row(s) remain. They are **not deleted** — "
            "the Excel workbook includes them on the `Invalid_Records` sheet."
        )

    try:
        csv_bytes = repo.export_csv()
        xlsx_bytes = repo.export_excel()
    except SahulatError as exc:
        st.error(str(exc))
        return
    except Exception as exc:  # noqa: BLE001
        st.error(f"The export could not be prepared: {exc}")
        return

    left, right = st.columns(2, gap="medium")
    with left:
        st.markdown("### 📄 CSV")
        st.caption("UTF-8 with BOM, so Excel opens special characters correctly.")
        st.download_button(
            "Download cleaned CSV",
            data=csv_bytes,
            file_name=repo.download_name("csv"),
            mime="text/csv",
            type="primary",
            width="stretch",
        )

    with right:
        st.markdown("### 📊 Excel workbook")
        st.caption(
            "Four sheets: `Clean_Data`, `Invalid_Records`, `Cleaning_Log`, `Summary`."
        )
        st.download_button(
            "Download cleaned Excel",
            data=xlsx_bytes,
            file_name=repo.download_name("xlsx"),
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
            width="stretch",
        )

    if validation is not None and validation.invalid_count:
        invalid_bytes = validation.invalid_frame.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Download invalid records separately (CSV)",
            data=invalid_bytes,
            file_name=Path(repo.download_name("csv")).stem.replace(
                "_cleaned", "_invalid_records"
            )
            + ".csv",
            mime="text/csv",
        )

    components.section("Final preview", "First rows of the file you are about to download.", "👀")
    components.table(dataset.working.head(10), height=320)
    st.caption(
        f"Source: {dataset.source.filename}"
        + (f" · sheet: {dataset.source.sheet}" if dataset.source.sheet else "")
        + " · the original upload remains unchanged in memory."
    )
