"""Entry point for the Sahulat Data Clean App.

Run from the project root with::

    streamlit run main.py

The small ``sys.path`` change lets Streamlit find the ``sahulat`` package in
``src/`` without requiring an editable install.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make ``src`` importable when running ``streamlit run main.py`` from anywhere.
SRC = Path(__file__).resolve().parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from sahulat.ui.app import StudentDataApp  # noqa: E402  (import after path setup)


def main() -> None:
    """Create and run the Streamlit application."""
    StudentDataApp().run()


if __name__ == "__main__":
    main()
