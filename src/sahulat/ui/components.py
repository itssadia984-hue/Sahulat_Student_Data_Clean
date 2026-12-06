"""Reusable Streamlit presentation components.

Keeping these helpers here avoids repeating HTML and table options in every
tab. They contain no cleaning or validation logic.
"""

from __future__ import annotations

import html
from typing import Any, Sequence

import pandas as pd
import streamlit as st

_FLASH_KEY = "_sahulat_flash"


# ----------------------------------------------------------------------
# Feedback
# ----------------------------------------------------------------------
def set_flash(message: str, kind: str = "success") -> None:
    """Queue a message that survives the next rerun."""
    st.session_state[_FLASH_KEY] = (kind, message)


def show_flash() -> None:
    """Display (and clear) a queued message."""
    payload = st.session_state.pop(_FLASH_KEY, None)
    if not payload:
        return
    kind, message = payload
    renderer = {
        "success": st.success,
        "info": st.info,
        "warning": st.warning,
        "error": st.error,
    }.get(kind, st.info)
    renderer(message)


# ----------------------------------------------------------------------
# Layout
# ----------------------------------------------------------------------
def hero(app_name: str, tagline: str, dataset: Any | None = None) -> None:
    """Render the gradient header, with a live dataset status chip."""
    if dataset is None:
        status = "No dataset loaded"
    else:
        sheet = f" · {dataset.source.sheet}" if dataset.source.sheet else ""
        status = f"{dataset.source.filename}{sheet} · {dataset.rows:,} rows"

    steps = ["1 · Upload", "2 · Analyse", "3 · Clean", "4 · Validate", "5 · Compare", "6 · Export"]
    steps_html = "".join(f'<span class="hero-step">{html.escape(step)}</span>' for step in steps)

    st.markdown(
        f"""
        <div class="hero">
            <span class="hero-badge">Student data quality studio</span>
            <div class="hero-status" title="{html.escape(status)}">{html.escape(status)}</div>
            <h1>🧹 {html.escape(app_name)}</h1>
            <p>{html.escape(tagline)} Upload a messy roster, understand every problem,
            clean it safely, validate the result and download a file you can trust.
            Your original upload is never modified.</p>
            <div class="hero-steps">{steps_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section(title: str, subtitle: str = "", icon: str = "") -> None:
    """Render a section heading with an optional subtitle."""
    icon_html = f"{html.escape(icon)} " if icon else ""
    subtitle_html = f"<p>{html.escape(subtitle)}</p>" if subtitle else ""
    st.markdown(
        f'<div class="section-head"><h2>{icon_html}{html.escape(title)}</h2>{subtitle_html}</div>',
        unsafe_allow_html=True,
    )


def kpi_row(items: Sequence[tuple[str, str, str]]) -> None:
    """Render a row of KPI cards.

    ``items`` is a sequence of ``(label, value, hint)`` tuples. Values are
    formatted by the caller.
    """
    if not items:
        return
    columns = st.columns(len(items), gap="small")
    for column, (label, value, hint) in zip(columns, items):
        with column:
            st.markdown(
                f"""
                <div class="kpi-card">
                    <div class="kpi-label">{html.escape(str(label))}</div>
                    <div class="kpi-value">{html.escape(str(value))}</div>
                    <div class="kpi-hint">{html.escape(str(hint))}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def table(df: pd.DataFrame, height: int = 360, **kwargs: Any) -> None:
    """A consistent, full-width data table."""
    st.dataframe(
        df,
        width="stretch",
        height=height,
        hide_index=True,
        **kwargs,
    )


def require_dataset(repo: Any) -> bool:
    """Show a friendly empty state and return ``False`` when no data is loaded."""
    if repo.dataset is None:
        st.info(
            "📤 Upload a CSV or Excel file on the **Dashboard** tab first. "
            "You can also try the built-in demo dataset."
        )
        return False
    return True


def format_int(value: object) -> str:
    """Format an integer with thousands separators."""
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return str(value)


def format_pct(value: object) -> str:
    """Format a percentage with one decimal place."""
    try:
        return f"{float(value):.1f}%"
    except (TypeError, ValueError):
        return str(value)
