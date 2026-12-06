"""The Streamlit controller that wires the UI tabs to the application services.

This module contains no cleaning or validation rules. It only builds the page,
renders the sidebar, and delegates each tab to its own module. That separation
keeps the presentation layer thin and the business logic testable.
"""

from __future__ import annotations

import streamlit as st

from ..config import Settings
from . import components
from .state import get_repository
from .tabs import analysis, cleaning, comparison, dashboard, export, validation
from .theme import inject_css


class StudentDataApp:
    """Top-level Streamlit application."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()
        self.tabs = (
            ("🏠 Dashboard", dashboard.render),
            ("🔎 Data Analysis", analysis.render),
            ("🧽 Data Cleaning", cleaning.render),
            ("✅ Data Validation", validation.render),
            ("⚖️ Comparison", comparison.render),
            ("📥 Export", export.render),
        )

    # ------------------------------------------------------------------
    # Entry point
    # ------------------------------------------------------------------
    def run(self) -> None:
        """Configure the page and render every section."""
        st.set_page_config(
            page_title=self.settings.app_name,
            page_icon="🧹",
            layout="wide",
            initial_sidebar_state="expanded",
        )
        inject_css()

        repo = get_repository()
        components.hero(self.settings.app_name, self.settings.tagline, repo.dataset)
        components.show_flash()

        self._sidebar(repo)
        self._tab_bar(repo)

        st.divider()
        st.caption(
            "Sahulat Data Clean App · Built with Python, Pandas and Streamlit · "
            "Your file stays in this browser session and is never uploaded to a third party."
        )

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _tab_bar(self, repo: object) -> None:
        tabs = st.tabs([label for label, _ in self.tabs])
        for tab, (_, render) in zip(tabs, self.tabs):
            with tab:
                render(repo)

    def _sidebar(self, repo: object) -> None:
        with st.sidebar:
            st.markdown(f"## 🧹 {self.settings.app_name}")
            st.caption(self.settings.tagline)

            self._status(repo)

            st.markdown("### ⚙️ Validation settings")
            self._settings_controls(repo)

            st.markdown("### 📋 Expected columns")
            st.caption(
                "**Required:** name, email  \n"
                "**Optional:** student ID, age, marks, class, section, gender, phone"
            )

            st.markdown("### 🔐 Privacy")
            st.caption(
                "Files are processed in memory for this session only. "
                "Nothing is written to disk and no external service is called."
            )

            st.divider()
            if st.button("🔄 Start a new session", width="stretch"):
                st.session_state.clear()
                st.rerun()

            st.caption("v1.0 · Python · Pandas · Streamlit")

    def _status(self, repo: object) -> None:
        dataset = getattr(repo, "dataset", None)
        st.markdown("### 📁 Current file")
        if dataset is None:
            st.info("No dataset loaded yet.")
            return

        st.success(f"**{dataset.source.filename}**")
        details = [f"{dataset.rows:,} rows", f"{dataset.columns} columns"]
        if dataset.source.sheet:
            details.append(f"sheet: {dataset.source.sheet}")
        st.caption(" · ".join(details))

        if dataset.has_changes:
            st.caption(
                f"{len(dataset.audit)} cleaning action(s) applied. "
                "The original upload is still intact."
            )

    def _settings_controls(self, repo: object) -> None:
        settings = getattr(repo, "settings", self.settings)

        age_range = st.slider(
            "Valid age range",
            min_value=0,
            max_value=120,
            value=(int(settings.age_min), int(settings.age_max)),
            step=1,
            help="Ages outside this range are flagged as validation errors.",
        )
        marks_range = st.slider(
            "Valid marks range",
            min_value=0,
            max_value=100,
            value=(int(settings.marks_min), int(settings.marks_max)),
            step=1,
            help="Marks outside this range are flagged as validation errors.",
        )

        if age_range != (settings.age_min, settings.age_max) or marks_range != (
            settings.marks_min,
            settings.marks_max,
        ):
            repo.update_settings(
                age_min=age_range[0],
                age_max=age_range[1],
                marks_min=float(marks_range[0]),
                marks_max=float(marks_range[1]),
            )
            components.set_flash("Validation limits updated.", "info")
            st.rerun()

        st.caption(
            f"Ages {age_range[0]}–{age_range[1]} · Marks {marks_range[0]}–{marks_range[1]}"
        )
