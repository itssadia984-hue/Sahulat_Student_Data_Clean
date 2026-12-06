"""Visual styling for the dashboard.

Streamlit exposes stable ``data-testid`` hooks for most widgets; a small
amount of CSS gives the app a clean, modern identity without fighting the
framework.
"""

from __future__ import annotations

import streamlit as st

_CSS = """
<style>
    :root {
        --ink: #0f172a;
        --muted: #64748b;
        --line: #e2e8f0;
        --teal: #0f766e;
        --teal-soft: #ccfbf1;
    }

    .block-container {
        padding-top: 1.2rem;
        padding-bottom: 3rem;
        max-width: 1320px;
    }

    h1, h2, h3, h4 { letter-spacing: -0.01em; }

    /* Hero -------------------------------------------------------- */
    .hero {
        position: relative;
        overflow: hidden;
        padding: 2.1rem 2.3rem;
        border-radius: 24px;
        background:
            radial-gradient(circle at 88% 12%, rgba(45, 212, 191, 0.30), transparent 42%),
            linear-gradient(118deg, #0b1220 0%, #0e2f2c 55%, #0f766e 100%);
        color: #f0fdfa;
        margin-bottom: 1.2rem;
        box-shadow: 0 18px 45px rgba(15, 23, 42, 0.16);
    }
    .hero h1 {
        font-size: 2.15rem;
        margin: 0.55rem 0 0.45rem;
        color: #f0fdfa;
    }
    .hero p {
        color: #ccfbf1;
        max-width: 760px;
        line-height: 1.6;
        margin: 0;
        font-size: 0.97rem;
    }
    .hero-badge {
        display: inline-block;
        font-size: 0.68rem;
        text-transform: uppercase;
        letter-spacing: 0.16em;
        color: #99f6e4;
        border: 1px solid rgba(153, 246, 228, 0.35);
        padding: 0.28rem 0.7rem;
        border-radius: 999px;
        background: rgba(15, 118, 110, 0.25);
        font-weight: 600;
    }
    .hero-steps {
        margin-top: 1.15rem;
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
    }
    .hero-step {
        font-size: 0.76rem;
        color: #ecfdf5;
        background: rgba(255, 255, 255, 0.08);
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 9px;
        padding: 0.28rem 0.6rem;
    }
    .hero-status {
        position: absolute;
        top: 1.35rem;
        right: 1.5rem;
        max-width: 44%;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        font-size: 0.75rem;
        color: #d1fae5;
        background: rgba(255, 255, 255, 0.10);
        border: 1px solid rgba(255, 255, 255, 0.18);
        border-radius: 999px;
        padding: 0.35rem 0.8rem;
    }

    /* KPI cards --------------------------------------------------- */
    .kpi-card {
        background: #ffffff;
        border: 1px solid var(--line);
        border-radius: 16px;
        padding: 0.95rem 1.05rem;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        height: 100%;
    }
    .kpi-label {
        font-size: 0.68rem;
        text-transform: uppercase;
        letter-spacing: 0.09em;
        color: var(--muted);
        font-weight: 700;
    }
    .kpi-value {
        font-size: 1.55rem;
        font-weight: 750;
        color: var(--ink);
        margin: 0.18rem 0 0.05rem;
        line-height: 1.15;
    }
    .kpi-hint {
        font-size: 0.72rem;
        color: #94a3b8;
        margin: 0;
        line-height: 1.35;
    }

    /* Section headings ------------------------------------------- */
    .section-head { margin: 1.25rem 0 0.7rem; }
    .section-head h2 {
        font-size: 1.12rem;
        margin: 0;
        color: var(--ink);
        font-weight: 700;
    }
    .section-head p {
        margin: 0.18rem 0 0;
        color: var(--muted);
        font-size: 0.85rem;
    }
    .subtle { color: var(--muted); font-size: 0.82rem; }

    /* Upload / buttons / tables ---------------------------------- */
    div[data-testid="stFileUploaderDropzone"] {
        background: #f8fafc;
        border: 1.5px dashed #cbd5e1;
        border-radius: 16px;
        padding: 0.6rem;
    }
    div[data-testid="stFileUploaderDropzone"]:hover { border-color: var(--teal); }

    .stButton > button { border-radius: 10px; font-weight: 600; }
    .stButton > button[kind="primary"] {
        background: var(--teal);
        border-color: var(--teal);
    }
    .stDownloadButton > button { border-radius: 10px; font-weight: 600; }

    .stTabs [data-baseweb="tab-list"] {
        gap: 0.2rem;
        background: #f1f5f9;
        padding: 0.28rem;
        border-radius: 12px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 9px;
        padding: 0.42rem 0.85rem;
        font-weight: 600;
    }
    .stTabs [aria-selected="true"] {
        background: #ffffff;
        box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08);
    }

    div[data-testid="stDataFrame"] {
        border: 1px solid var(--line);
        border-radius: 14px;
        overflow: hidden;
    }
    div[data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid var(--line);
        border-radius: 14px;
        padding: 0.7rem 0.9rem;
    }

    @media (max-width: 720px) {
        .hero { padding: 1.4rem; }
        .hero h1 { font-size: 1.6rem; }
        .hero-status { display: none; }
    }
</style>
"""


def inject_css() -> None:
    """Inject the application stylesheet once per run."""
    st.markdown(_CSS, unsafe_allow_html=True)
