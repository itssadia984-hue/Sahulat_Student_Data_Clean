"""Dashboard tab: introduction, upload and dataset summary."""

from __future__ import annotations

import hashlib
from typing import Any

import pandas as pd
import streamlit as st

from ...config import SAMPLE_DATASET_PATH
from ...errors import SahulatError
from .. import components


def render(repo: Any) -> None:
    """Render the landing tab."""
    if repo.dataset is None:
        components.section(
            "Upload student data",
            "CSV, XLSX and XLSM files are supported. Nothing is sent to a server.",
            "📤",
        )
        left, right = st.columns([3, 1], gap="large")
        with left:
            _upload_widget(repo)
        with right:
            st.markdown("**No file handy?**")
            st.caption("Explore the app with a deliberately messy roster.")
            _demo_button(repo)
            st.caption("The original upload is always preserved for comparison.")
        _empty_guide()
        return

    with st.expander("📤 Upload a different dataset", expanded=False):
        _upload_widget(repo)

    _sheet_selector(repo)
    _summary(repo)


# ----------------------------------------------------------------------
# Upload
# ----------------------------------------------------------------------
def _upload_widget(repo: Any) -> None:
    uploaded = st.file_uploader(
        "Drop a CSV or Excel file here",
        type=["csv", "xlsx", "xlsm"],
        key="upload",
        help="Maximum 200 MB. The original file is kept untouched in memory.",
    )
    if uploaded is None:
        return

    raw = uploaded.getvalue()
    digest = hashlib.sha256(raw).hexdigest()
    if digest == repo.file_digest:
        return

    try:
        repo.load(raw, uploaded.name)
    except SahulatError as exc:
        st.error(str(exc))
    except Exception as exc:  # noqa: BLE001 - last-resort UI guard
        st.error(f"Something went wrong while reading this file: {exc}")
    else:
        components.set_flash(f"Loaded **{uploaded.name}** successfully.")
        st.rerun()


def _demo_button(repo: Any) -> None:
    if not SAMPLE_DATASET_PATH.exists():
        st.caption("Demo file not found in `datasets/`.")
        return
    if st.button("▶ Load demo dataset", width="stretch", key="load_demo"):
        try:
            repo.load(SAMPLE_DATASET_PATH.read_bytes(), SAMPLE_DATASET_PATH.name)
        except SahulatError as exc:
            st.error(str(exc))
        else:
            components.set_flash("Demo dataset loaded with missing values, duplicates and invalid records.")
            st.rerun()


def _empty_guide() -> None:
    components.section("What this app does", "A complete, safe workflow in six steps.", "🧭")
    columns = st.columns(3, gap="small")
    cards = [
        ("🔎 Understand", "Profile rows, columns, data types, missing values and duplicates."),
        ("🧽 Clean", "Trim spaces, standardise names and fix duplicates with an undo trail."),
        ("✅ Validate", "Flag invalid emails, ages and marks without deleting records."),
        ("⚖️ Compare", "See original vs cleaned metrics side by side."),
        ("📥 Export", "Download CSV or a formatted Excel workbook with four sheets."),
        ("🔒 Private", "Everything runs in memory on this machine; no external calls."),
    ]
    for start in range(0, len(cards), 3):
        columns = st.columns(3, gap="small")
        for column, (title, body) in zip(columns, cards[start : start + 3]):
            with column:
                st.markdown(f"**{title}**")
                st.caption(body)


# ----------------------------------------------------------------------
# Workbook sheets
# ----------------------------------------------------------------------
def _sheet_selector(repo: Any) -> None:
    if len(repo.sheet_names) <= 1:
        return

    current = repo.active_sheet or repo.sheet_names[0]
    index = repo.sheet_names.index(current) if current in repo.sheet_names else 0
    choice = st.selectbox(
        "Workbook sheet",
        repo.sheet_names,
        index=index,
        key=repo.widget_key("sheet"),
    )
    if choice != repo.active_sheet:
        try:
            repo.switch_sheet(choice)
        except SahulatError as exc:
            st.error(str(exc))
        else:
            components.set_flash(f"Switched to sheet **{choice}**.")
            st.rerun()


# ----------------------------------------------------------------------
# Summary
# ----------------------------------------------------------------------
def _summary(repo: Any) -> None:
    dataset = repo.dataset
    profile = repo.profile()
    quality = repo.quality()
    validation = repo.ensure_validation()
    if profile is None or quality is None:
        return

    components.section(
        "Dataset overview",
        "Everything below refers to the current working copy. The original is preserved.",
        "📊",
    )

    components.kpi_row(
        [
            ("Rows", components.format_int(profile.rows), "current working copy"),
            ("Columns", components.format_int(profile.columns), "fields detected"),
            (
                "Missing cells",
                components.format_int(profile.missing_cells),
                f"{profile.missing_pct:.1f}% of all cells",
            ),
            (
                "Duplicate rows",
                components.format_int(profile.duplicate_rows),
                "exact duplicate records",
            ),
            (
                "Invalid records",
                components.format_int(validation.invalid_count) if validation else "—",
                "rows failing validation",
            ),
            ("Quality score", f"{quality.score:.1f}", "out of 100"),
        ]
    )

    meta = [dataset.source.filename, f"{dataset.source.size_mb} MB"]
    if dataset.source.sheet:
        meta.append(f"sheet: {dataset.source.sheet}")
    else:
        meta.append(f"encoding: {dataset.source.encoding}")
    meta.append(f"uploaded: {dataset.created_at}")
    st.caption(" · ".join(meta))

    missing_required = repo.schema.missing_required(dataset.raw.columns)
    if missing_required:
        st.warning(
            "These required columns were not recognised: **"
            + ", ".join(missing_required)
            + "**. Rename the headings to enable the matching checks."
        )

    _mapping_table(repo)
    _issues(repo, quality)


def _mapping_table(repo: Any) -> None:
    dataset = repo.dataset
    rows = []
    for spec in repo.schema.specs:
        actual = dataset.schema_map.get(spec.name)
        if actual:
            status = "Mapped"
        elif spec.required:
            status = "Missing (required)"
        else:
            status = "Not found (optional)"
        rows.append(
            {
                "Expected field": spec.name,
                "Detected column": actual or "—",
                "Status": status,
            }
        )

    with st.expander("🧩 Column mapping", expanded=False):
        components.table(pd.DataFrame(rows), height=330)
        if dataset.schema_map:
            st.caption(
                "The app matched headings automatically. Extra columns are preserved untouched."
            )


def _issues(repo: Any, quality: Any) -> None:
    components.section("Top findings", "The highest-impact issues in the current file.", "🩺")
    issues = quality.to_frame()
    if issues.empty:
        st.success("No structural issues were detected. The dataset looks clean.")
        return

    severity_order = {"Error": 0, "Warning": 1, "Info": 2}
    issues = issues.copy()
    issues["_order"] = issues["Severity"].map(severity_order).fillna(3)
    issues = issues.sort_values(["_order", "Affected"], ascending=[True, False]).drop(
        columns="_order"
    )
    components.table(issues.head(10), height=min(360, 60 + 35 * min(len(issues), 10)))
    if len(issues) > 10:
        st.caption(f"Showing 10 of {len(issues)} findings. Open Data Analysis for the full picture.")
    st.caption("Next: review the data in **Data Analysis**, then fix it in **Data Cleaning**.")
