"""Streamlit session-state helpers.

The repository itself is plain Python; this module is the only bridge between
it and ``st.session_state``.
"""

from __future__ import annotations

import streamlit as st

from ..services import SessionRepository

_REPOSITORY_KEY = "sahulat_repository"


def get_repository() -> SessionRepository:
    """Return the repository for this browser session, creating it once."""
    if _REPOSITORY_KEY not in st.session_state:
        st.session_state[_REPOSITORY_KEY] = SessionRepository()
    return st.session_state[_REPOSITORY_KEY]


def reset_session() -> None:
    """Start a completely fresh session."""
    st.session_state.clear()
    st.rerun()
