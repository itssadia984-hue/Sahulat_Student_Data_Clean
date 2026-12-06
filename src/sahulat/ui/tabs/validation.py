"""Data Validation tab: rules, warnings and invalid records."""

from __future__ import annotations

from typing import Any

import streamlit as st

from .. import components


def render(repo: Any) -> None:
    """Render validation results and the invalid-records table."""
    if not components.require_dataset(repo):
        return

    components.section(
        "Validate student records",
        "Rules flag problems; they never delete or change a row. Clean the data, then re-run.",
        "✅",
    )

    button_col, note_col = st.columns([1, 3], gap="small")
    with button_col:
        if st.button("🔄 Re-run validation", width="stretch"):
            repo.ensure_validation(force=True)
            components.set_flash("Validation refreshed for the current working data.")
            st.rerun()
    with note_col:
        st.caption("Validation runs automatically when the data changes; this button forces a refresh.")

    result = repo.ensure_validation()
    if result is None:
        st.info("Load a dataset to run validation.")
        return

    for warning in result.warnings:
        st.warning(warning)

    components.kpi_row(
        [
            ("Invalid records", components.format_int(result.invalid_count), "rows failing a rule"),
            ("Valid records", components.format_int(result.valid_count), "rows passing every rule"),
            (
                "Email errors",
                components.format_int(result.count("Email format")),
                "bad addresses",
            ),
            ("Age errors", components.format_int(result.count("Age")), "outside the allowed range"),
            (
                "Marks errors",
                components.format_int(result.count("Marks")),
                "outside the allowed range",
            ),
            (
                "Duplicate emails",
                components.format_int(result.duplicate_email_count),
                "shared addresses (warning)",
            ),
        ]
    )

    if not result.checks:
        st.info("No recognised columns were available to validate.")
        return

    components.section("Rule summary", "Each check runs on one detected column.", "📋")
    components.table(result.check_frame(), height=min(400, 70 + 38 * len(result.checks)))

    components.section(
        "Invalid records",
        "These rows need a human decision. They remain in the dataset and export.",
        "🚩",
    )

    if result.invalid_count == 0:
        st.success("Every checked record passed. Nothing needs manual attention.")
        return

    st.error(
        f"**{result.invalid_count:,}** row(s) failed at least one rule. "
        "Review the reasons below, fix the source data, and re-upload if needed."
    )
    components.table(result.invalid_frame, height=440)

    invalid_bytes = result.invalid_frame.to_csv(index=False).encode("utf-8-sig")
    file_name = repo.download_name("csv").replace("_cleaned", "_invalid_records")
    st.download_button(
        "⬇️ Download invalid records (CSV)",
        data=invalid_bytes,
        file_name=file_name,
        mime="text/csv",
    )
