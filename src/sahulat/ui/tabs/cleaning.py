"""Data Cleaning tab: duplicates, text, missing values and the audit log."""

from __future__ import annotations

from typing import Any

import streamlit as st

from ...cleaning.missing import strategy_options
from ...utils.data import blank_mask
from .. import components


def render(repo: Any) -> None:
    """Render the cleaning workspace."""
    if not components.require_dataset(repo):
        return

    dataset = repo.dataset
    df = dataset.working
    profile = repo.profile()
    if profile is None:
        return

    components.section(
        "Clean the data",
        "Every action is recorded and can be undone. Preview the impact before applying.",
        "🧽",
    )

    components.kpi_row(
        [
            ("Rows", components.format_int(profile.rows), "working copy"),
            ("Missing cells", components.format_int(profile.missing_cells), "still to handle"),
            ("Duplicate rows", components.format_int(profile.duplicate_rows), "exact matches"),
            ("Steps applied", components.format_int(len(dataset.audit)), "in the audit log"),
        ]
    )

    _history_controls(repo)

    duplicate_tab, text_tab, missing_tab, log_tab = st.tabs(
        ["👥 Duplicates", "🔤 Text & names", "🕳️ Missing values", "🧾 Cleaning log"]
    )

    with duplicate_tab:
        _duplicates(repo, df)

    with text_tab:
        _text(repo, df)

    with missing_tab:
        _missing(repo, df)

    with log_tab:
        _log(repo)


# ----------------------------------------------------------------------
def _history_controls(repo: Any) -> None:
    dataset = repo.dataset
    undo_col, reset_col, info_col = st.columns([1, 1, 2], gap="small")

    with undo_col:
        if st.button(
            "↩️ Undo last step",
            disabled=not dataset.can_undo,
            width="stretch",
            help=f"Undo: {dataset.undo_label}" if dataset.undo_label else "Nothing to undo",
        ):
            label = repo.undo()
            components.set_flash(
                f"Undid **{label}**. The data is back to the previous version."
                if label
                else "There was nothing to undo.",
                "info",
            )
            st.rerun()

    with reset_col:
        if st.button(
            "♻️ Reset all",
            disabled=not dataset.has_changes,
            width="stretch",
        ):
            repo.reset_cleaning()
            components.set_flash("All cleaning was discarded. The original upload is back.", "info")
            st.rerun()

    with info_col:
        if dataset.has_changes:
            st.caption(
                f"{len(dataset.audit)} action(s) applied. "
                "Undo removes the latest one; Reset returns to the uploaded file."
            )
        else:
            st.caption("No changes yet. The working data still matches the upload.")


def _duplicates(repo: Any, df: Any) -> None:
    dataset = repo.dataset
    preferred = [
        column
        for key in ("student_id", "email", "name")
        if (column := dataset.schema_map.get(key))
    ]
    subset = st.multiselect(
        "Columns that identify one student",
        list(df.columns),
        default=preferred or list(df.columns),
        key=repo.widget_key("clean_duplicate_subset"),
        help="Leave empty to compare every column. Clean spaces and casing first for the best results.",
    )

    keep_label = st.radio(
        "Which record should be kept?",
        ["First occurrence", "Last occurrence"],
        horizontal=True,
        key=repo.widget_key("duplicate_keep"),
    )
    keep = "first" if keep_label == "First occurrence" else "last"

    preview = repo.cleaner.duplicates.preview(df, subset, keep)
    key_label = ", ".join(subset) if subset else "all columns"
    st.caption(
        f"**{preview:,}** row(s) would be removed using **{key_label}** "
        f"(keeping the {keep} occurrence)."
    )
    if not subset:
        st.info("No key selected, so whole rows are compared.")

    if st.button(
        f"🧹 Remove {preview:,} duplicate row(s)",
        type="primary",
        disabled=preview == 0,
        key=repo.widget_key("remove_duplicates_button"),
    ):
        _finish(repo.remove_duplicates(subset, keep))


def _text(repo: Any, df: Any) -> None:
    mapping = repo.dataset.schema_map
    name_column = mapping.get("name")
    email_column = mapping.get("email")
    gender_column = mapping.get("gender")
    section_column = mapping.get("section")

    st.caption(
        "Detected: "
        f"name = **{name_column or 'not found'}**, "
        f"email = **{email_column or 'not found'}**, "
        f"gender = **{gender_column or 'not found'}**, "
        f"section = **{section_column or 'not found'}**."
    )

    col_a, col_b = st.columns(2)
    with col_a:
        whitespace = st.checkbox(
            "Clean extra spaces (all text columns)",
            value=True,
            key=repo.widget_key("text_whitespace"),
        )
        names = st.checkbox(
            "Standardize names (Title Case, remove titles)",
            value=bool(name_column),
            disabled=not name_column,
            key=repo.widget_key("text_names"),
        )
    with col_b:
        emails = st.checkbox(
            "Lower-case email addresses",
            value=bool(email_column),
            disabled=not email_column,
            key=repo.widget_key("text_emails"),
        )
        categories = st.checkbox(
            "Unify gender and section values",
            value=bool(gender_column or section_column),
            disabled=not (gender_column or section_column),
            key=repo.widget_key("text_categories"),
        )

    options = repo.cleaner.build_text_options(
        mapping,
        clean_whitespace=whitespace,
        standardize_names=names and bool(name_column),
        lowercase_emails=emails and bool(email_column),
        standardize_categories=categories,
    )
    preview = repo.cleaner.text.preview(df, options)
    st.caption(f"**{preview:,}** cell(s) would be changed by these text options.")

    if st.button(
        "✨ Apply text cleaning",
        type="primary",
        disabled=preview == 0,
        key=repo.widget_key("apply_text_button"),
    ):
        _finish(repo.standardize_text(options))


def _missing(repo: Any, df: Any) -> None:
    missing_columns = [column for column in df.columns if bool(blank_mask(df[column]).any())]
    if not missing_columns:
        st.success("No missing values remain in the working copy.")
        return

    total_missing = int(sum(int(blank_mask(df[column]).sum()) for column in missing_columns))
    st.caption(
        f"**{total_missing:,}** missing cells across **{len(missing_columns)}** columns. "
        "Mean/median fills for age and marks are clamped to the configured valid range."
    )

    shown = missing_columns[:30]
    with st.form(key=repo.widget_key("missing_form")):
        strategies: dict[str, str] = {}
        for column in shown:
            count = int(blank_mask(df[column]).sum())
            strategies[column] = st.selectbox(
                f"{column} — {count} missing",
                strategy_options(df[column]),
                key=repo.widget_key(f"missing_strategy_{column}"),
            )
        submitted = st.form_submit_button(
            "Apply missing-value strategies", type="primary"
        )

    if len(missing_columns) > len(shown):
        st.caption(
            f"Showing the first {len(shown)} of {len(missing_columns)} columns. "
            "Handle the rest after applying this batch."
        )

    if submitted:
        _finish(repo.handle_missing(strategies))


def _log(repo: Any) -> None:
    log = repo.dataset.audit.to_frame()
    if log.empty:
        st.info("The cleaning log is empty. Applied actions will appear here.")
        return
    components.table(log, height=360)
    st.caption(
        "This log is included in the Excel export. The original file is never overwritten."
    )


# ----------------------------------------------------------------------
def _finish(action: Any) -> None:
    if action.changed:
        components.set_flash(f"**{action.step}** — {action.summary}")
    else:
        components.set_flash(f"{action.step}: {action.summary}", "info")
    st.rerun()
