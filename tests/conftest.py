"""Shared fixtures for the Sahulat test-suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from sahulat.config import SAMPLE_DATASET_PATH, Settings  # noqa: E402
from sahulat.schema import StudentSchema  # noqa: E402
from sahulat.services import SessionRepository  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings()


@pytest.fixture()
def schema() -> StudentSchema:
    return StudentSchema()


@pytest.fixture()
def messy_frame() -> pd.DataFrame:
    """A small frame containing every problem the app is built to handle."""
    return pd.DataFrame(
        {
            "Student ID": ["001", "002", "003", "002", "005"],
            "Student Name": ["  ali  raza ", "SARA  khan", "MR. JOHN O'BRIEN", "SARA  khan", ""],
            "Email": [
                " ALI@EXAMPLE.COM ",
                "sara@example",
                "john.obrien@example.com",
                "sara@example",
                "bad-email",
            ],
            "Age": ["12", "14", "150", "14", None],
            "Marks": ["88", "120", "-5", "120", None],
            "Gender": ["m", "FEMALE", "male", "FEMALE", "f"],
            "Section": ["a", "B", "b", "B", ""],
        }
    )


@pytest.fixture()
def messy_csv(messy_frame: pd.DataFrame) -> bytes:
    return messy_frame.to_csv(index=False).encode("utf-8")


@pytest.fixture()
def repo() -> SessionRepository:
    repository = SessionRepository()
    repository.load(SAMPLE_DATASET_PATH.read_bytes(), SAMPLE_DATASET_PATH.name)
    return repository


@pytest.fixture()
def empty_repo() -> SessionRepository:
    return SessionRepository()
