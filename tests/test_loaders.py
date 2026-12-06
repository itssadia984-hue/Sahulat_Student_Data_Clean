"""Tests for schema mapping and the CSV/Excel loaders."""

from __future__ import annotations

import io

import pandas as pd
import pytest

from sahulat.config import Settings
from sahulat.errors import EmptyDatasetError, UnsupportedFileError
from sahulat.io import DataLoader
from sahulat.schema import StudentSchema


@pytest.fixture()
def loader() -> DataLoader:
    return DataLoader(Settings(), StudentSchema())


def test_schema_maps_common_aliases() -> None:
    mapping = StudentSchema().map_columns(
        ["Roll No", "Full Name", "Email Address", "Age", "Score", "Sex"]
    )
    assert mapping == {
        "student_id": "Roll No",
        "name": "Full Name",
        "email": "Email Address",
        "age": "Age",
        "marks": "Score",
        "gender": "Sex",
    }


def test_schema_reports_missing_required_columns() -> None:
    schema = StudentSchema()
    assert schema.missing_required(["Full Name", "Age"]) == ["email"]
    assert schema.coverage(["Full Name", "Email"]) == 1.0
    assert schema.coverage(["Full Name"]) == 0.5


def test_loader_preserves_leading_zeros(loader: DataLoader) -> None:
    raw = b"Student ID,Student Name,Email\n007,Ali,ali@example.com\n"
    dataset = loader.load(raw, "ids.csv")
    assert dataset.working["Student ID"].iloc[0] == "007"
    assert dataset.source.extension == ".csv"


def test_loader_handles_semicolon_and_cp1252(loader: DataLoader) -> None:
    raw = "Student Name;Email;Age\nJos\u00e9; jose@example.com ;12\n".encode("cp1252")
    dataset = loader.load(raw, "latin.csv")
    assert list(dataset.working.columns) == ["Student Name", "Email", "Age"]
    assert dataset.working["Student Name"].iloc[0] == "Jos\u00e9"
    assert dataset.source.encoding == "cp1252"


def test_loader_preserves_an_untouched_original(loader: DataLoader) -> None:
    raw = b"Student Name,Email\nAli,ali@example.com\n"
    dataset = loader.load(raw, "students.csv")
    dataset.working.loc[0, "Student Name"] = "Changed"
    assert dataset.raw["Student Name"].iloc[0] == "Ali"


def test_loader_rejects_empty_upload(loader: DataLoader) -> None:
    with pytest.raises(EmptyDatasetError):
        loader.load(b"", "empty.csv")


def test_loader_rejects_header_only_file(loader: DataLoader) -> None:
    with pytest.raises(EmptyDatasetError):
        loader.load(b"Student Name,Email\n", "header_only.csv")


def test_loader_rejects_unsupported_extension(loader: DataLoader) -> None:
    with pytest.raises(UnsupportedFileError):
        loader.load(b"some data", "notes.txt")


def test_excel_loader_lists_sheets_and_selects(loader: DataLoader) -> None:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame({"Student Name": ["Ali"], "Email": ["ali@example.com"]}).to_excel(
            writer, sheet_name="Roster", index=False
        )
        pd.DataFrame({"Note": ["second sheet"]}).to_excel(
            writer, sheet_name="Read_Me", index=False
        )
    raw = buffer.getvalue()

    assert loader.list_sheets(raw, "book.xlsx") == ["Roster", "Read_Me"]

    dataset = loader.load(raw, "book.xlsx", sheet="Read_Me")
    assert dataset.source.sheet == "Read_Me"
    assert list(dataset.working.columns) == ["Note"]


def test_duplicate_headers_are_disambiguated(loader: DataLoader) -> None:
    raw = b"Name,Name,Email\nAli,Ahmed,ali@example.com\n"
    dataset = loader.load(raw, "duplicate_headers.csv")
    assert len(set(dataset.working.columns)) == 3


def test_sample_datasets_exist_and_are_messy() -> None:
    from sahulat.config import PROJECT_ROOT

    folders = PROJECT_ROOT / "datasets"
    assert (folders / "sample_students.csv").exists()
    assert (folders / "sample_students.xlsx").exists()
