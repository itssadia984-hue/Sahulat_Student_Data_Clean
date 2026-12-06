"""Comparison tab: original vs cleaned dataset."""

from __future__ import annotations

from typing import Any

import streamlit as st

from .. import components


def render(repo: Any) -> None:
    """Render before/after metrics, previews and the cleaning log."""
    if not components.require_dataset(repo):
        return

    dataset = repo.dataset
    before = repo.before_profile
    after = repo.profile()
    quality_before = repo.quality_before()
    quality_after = repo.quality()
    validation = repo.ensure_validation()
    stats = repo.action_stats()
    if before is None or after is None or quality_after is None:
        return

    components.section(
        "Original vs cleaned",
        "The original upload is still in memory and never overwritten.",
        "⚖️",
    )

    components.kpi_row(
        [
            ("Rows", f"{before.rows:,} → {after.rows:,}", "original → cleaned"),
            (
                "Duplicates removed",
                components.format_int(stats["duplicates_removed"]),
                "rows dropped",
            ),
            (
                "Missing values handled",
                components.format_int(stats["missing_filled"]),
                f"{stats['rows_dropped']:,} row(s) dropped",
            ),
            (
                "Invalid records",
                components.format_int(validation.invalid_count) if validation else "—",
                "remaining after cleaning",
            ),
            (
                "Quality score",
                f"{quality_before.score if quality_before else 0:.1f} → {quality_after.score:.1f}",
                "out of 100",
            ),
        ]
    )

    components.section("Metric comparison", "Changes are calculated from the audit trail.", "📈")
    components.table(repo.summary_frame(), height=460)

    st.caption(
        f"Whitespace fixes: {stats['whitespace_fixed']:,} · "
        f"Names standardized: {stats['names_fixed']:,} · "
        f"Actions applied: {len(dataset.audit):,}"
    )

    components.section("Side-by-side preview", "First five rows of each version.", "🪞")
    left, right = st.columns(2, gap="medium")
    with left:
        st.markdown("**Original upload**")
        components.table(dataset.raw.head(5), height=260)
    with right:
        st.markdown("**Current cleaned data**")
        components.table(dataset.working.head(5), height=260)

    components.section("Cleaning log", "Every applied action, in order.", "🧾")
    log = dataset.audit.to_frame()
    if log.empty:
        st.info("No cleaning actions have been applied yet.")
    else:
        components.table(log, height=min(420, 70 + 38 * len(log)))
