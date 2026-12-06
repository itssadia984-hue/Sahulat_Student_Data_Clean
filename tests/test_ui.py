"""UI smoke tests using Streamlit's official AppTest harness."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_app_boots_and_loads_the_demo_dataset() -> None:
    app = AppTest.from_file(str(ROOT / "main.py"), default_timeout=90)
    app.run()

    assert not app.exception
    assert len(app.tabs) == 6  # the six top-level sections

    app.button(key="load_demo").click().run()
    assert not app.exception

    repo = app.session_state["sahulat_repository"]
    assert repo.dataset is not None
    assert repo.dataset.rows == 26
    assert repo.dataset.columns == 10
    assert repo.ensure_validation().invalid_count > 0


def test_cleaning_button_updates_the_dataset() -> None:
    app = AppTest.from_file(str(ROOT / "main.py"), default_timeout=90)
    app.run()
    app.button(key="load_demo").click().run()

    repo = app.session_state["sahulat_repository"]
    key = f"apply_text_button_{repo.file_digest[:10]}"
    app.button(key=key).click().run()

    assert not app.exception
    repo = app.session_state["sahulat_repository"]
    assert len(repo.dataset.audit) == 1
    assert repo.dataset.working["Student Name"].iloc[0] == "Ali Raza"
