"""Data Analysis tab: preview, structure, missing values and duplicates."""

from __future__ import annotations

from typing import Any

import streamlit as st

from .. import components


def render(repo: Any) -> None:
    """Render read-only analysis screens."""
    if not components.require_dataset(repo):
        return

    dataset = repo.dataset
    df = dataset.working
    profile = repo.profile()
    if profile is None:
        return

    components.section(
        "Analyse the dataset",
        "Inspect the raw facts before changing anything. All numbers refer to the working copy.",
        "🔎",
    )

    components.kpi_row(
        [
            ("Rows", components.format_int(profile.rows), "records in the working copy"),
            ("Columns", components.format_int(profile.columns), "fields"),
            ("Missing cells", components.format_int(profile.missing_cells), f"{profile.missing_pct:.1f}% of cells"),
            ("Duplicate rows", components.format_int(profile.duplicate_rows), "exact matches"),
            ("Memory", f"{profile.memory_kb:,.1f} KB", "in-memory size"),
        ]
    )

    preview_tab, structure_tab, missing_tab, duplicate_tab = st.tabs(
        ["📄 Preview", "🧱 Structure", "🕳️ Missing values", "👥 Duplicates"]
    )

    with preview_tab:
        _preview(repo, df)

    with structure_tab:
        components.table(profile.dtype_frame(), height=430)
        st.caption(
            "Uploaded values are kept as objects so IDs such as `001` are not converted "
            "to numbers. Validation parses numbers without changing the stored data."
        )

    with missing_tab:
        _missing(profile)

    with duplicate_tab:
        _duplicates(repo, df, profile)


# ----------------------------------------------------------------------
def _preview(repo: Any, df: Any) -> None:
    if len(df) == 0:
        st.warning("No rows remain in the working copy. Use **Undo** in Data Cleaning.")
        return

    max_rows = max(1, min(500, len(df)))
    default_rows = max(1, min(repo.settings.preview_rows, max_rows))
    rows = st.slider(
        "Rows to preview",
        min_value=1,
        max_value=max_rows,
        value=default_rows,
        key=repo.widget_key("preview_rows"),
    )
    columns = st.multiselect(
        "Columns to show",
        list(df.columns),
        default=list(df.columns),
        key=repo.widget_key("preview_columns"),
    )

    if not columns:
        st.info("Select at least one column to preview the data.")
        return

    st.caption(f"Showing {min(rows, len(df)):,} of {len(df):,} rows.")
    components.table(df[columns].head(rows), height=430)


def _missing(profile: Any) -> None:
    if profile.missing_cells == 0:
        st.success("No missing values were found in the working copy.")
        return

    missing = profile.missing_frame().sort_values("Missing", ascending=False, ignore_index=True)
    st.caption(
        f"**{profile.missing_cells:,}** missing cells across "
        f"**{int((missing['Missing'] > 0).sum()):,}** columns."
    )
    components.table(missing, height=370)

    chart_data = missing.loc[missing["Missing"] > 0, ["Column", "Missing"]].set_index("Column")
    st.bar_chart(chart_data, height=260, width="stretch")


def _duplicates(repo: Any, df: Any, profile: Any) -> None:
    preferred = [
        dataset_column
        for key in ("student_id", "email", "name")
        if (dataset_column := repo.dataset.schema_map.get(key))
    ]
    default = preferred or list(df.columns)
    subset = st.multiselect(
        "Identify duplicates using these columns",
        list(df.columns),
        default=default,
        key=repo.widget_key("analysis_duplicate_subset"),
        help="Leave empty to compare entire rows.",
    )

    count = repo.analyzer.duplicate_count(df, subset)
    components.kpi_row(
        [
            ("Duplicate rows", components.format_int(count), "on the selected key"),
            ("Exact duplicates", components.format_int(profile.duplicate_rows), "whole-row matches"),
        ]
    )

    if count == 0:
        st.success("No duplicates were found for this selection.")
        return

    st.caption("Rows are grouped so you can inspect which records belong together.")
    groups = repo.analyzer.duplicate_groups(df, subset)
    components.table(groups.head(500), height=400)
    if len(groups) > 500:
        st.caption("Showing the first 500 duplicate rows.")
