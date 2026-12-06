"""End-to-end tests for the session repository and exporters."""

from __future__ import annotations

import io

import pandas as pd
import pytest

from sahulat.services import SessionRepository


PIPELINE_CSV = (
    "Student Name,Email,Age,Marks,Student ID\n"
    "  ali  raza , ALI@EXAMPLE.COM ,12,88,S1\n"
    "Sara Khan,sara@example,150,120,S2\n"
    "Ali Raza,ali@example.com,12,88,S1\n"
    "Bilal Khan,bilal@example.com,,,S3\n"
).encode()


@pytest.fixture()
def pipeline_repo() -> SessionRepository:
    repo = SessionRepository()
    repo.load(PIPELINE_CSV, "students.csv")
    return repo


def test_loading_the_demo_dataset(repo: SessionRepository) -> None:
    assert repo.dataset is not None
    assert repo.dataset.rows == 26
    assert repo.dataset.columns == 10
    assert repo.dataset.schema_map["name"] == "Student Name"
    assert repo.profile().missing_cells == 35
    assert repo.profile().duplicate_rows == 1
    assert repo.before_validation is not None
    assert repo.before_validation.invalid_count > 0
    assert 0 < repo.quality().score <= 100
    assert repo.file_digest
    assert repo.widget_key("x").startswith("x_")


def test_full_cleaning_pipeline(pipeline_repo: SessionRepository) -> None:
    repo = pipeline_repo
    mapping = repo.dataset.schema_map
    options = repo.cleaner.build_text_options(mapping)

    text_action = repo.standardize_text(options)
    assert text_action.changed
    assert text_action.parameters["names_fixed"] >= 1

    duplicate_action = repo.remove_duplicates([mapping["name"], mapping["email"]])
    assert duplicate_action.rows_affected == 1
    assert repo.dataset.rows == 3

    missing_action = repo.handle_missing(
        {mapping["age"]: "Fill with mean", mapping["marks"]: "Fill with mean"}
    )
    assert missing_action.parameters["filled_cells"] == 2
    assert missing_action.parameters["clamped_to_range"] == ["Marks"]

    working = repo.dataset.working
    assert working[mapping["name"]].tolist() == ["Ali Raza", "Sara Khan", "Bilal Khan"]
    assert working[mapping["email"]].tolist() == [
        "ali@example.com",
        "sara@example",
        "bilal@example.com",
    ]
    assert working.loc[working.index[-1], mapping["age"]] == 81
    assert working.loc[working.index[-1], mapping["marks"]] == 100

    stats = repo.action_stats()
    assert stats["duplicates_removed"] == 1
    assert stats["missing_filled"] == 2
    assert stats["whitespace_fixed"] > 0
    assert stats["names_fixed"] >= 1

    result = repo.ensure_validation()
    assert result is not None
    assert result.invalid_count == 1
    assert result.count("Email format") == 1

    summary = repo.summary_frame()
    assert set(summary.columns) == {"Metric", "Original", "Cleaned", "Change"}
    assert "Quality score" in set(summary["Metric"])
    invalid_row = summary.loc[summary["Metric"] == "Invalid records"].iloc[0]
    assert invalid_row["Original"] == f"{repo.before_validation.invalid_count:,}"


def test_undo_and_reset(pipeline_repo: SessionRepository) -> None:
    repo = pipeline_repo
    original_rows = repo.dataset.rows
    mapping = repo.dataset.schema_map
    repo.standardize_text(repo.cleaner.build_text_options(mapping))
    repo.remove_duplicates([mapping["name"], mapping["email"]])

    assert repo.dataset.rows == original_rows - 1
    assert len(repo.dataset.audit) == 2

    label = repo.undo()
    assert label == "Remove duplicates"
    assert repo.dataset.rows == original_rows
    assert len(repo.dataset.audit) == 1

    repo.reset_cleaning()
    assert repo.dataset.rows == original_rows
    assert len(repo.dataset.audit) == 0
    assert repo.dataset.working.equals(repo.dataset.raw)


def test_settings_update_rebuilds_validation(pipeline_repo: SessionRepository) -> None:
    repo = pipeline_repo

    before = repo.ensure_validation().count("Marks")
    repo.update_settings(marks_max=50.0)
    after = repo.ensure_validation(force=True).count("Marks")

    assert repo.settings.marks_max == 50.0
    assert after > before
    assert repo.validation_service.validator.settings.marks_max == 50.0


def test_export_csv_and_excel(pipeline_repo: SessionRepository) -> None:
    repo = pipeline_repo
    repo.standardize_text(repo.cleaner.build_text_options(repo.dataset.schema_map))

    csv_bytes = repo.export_csv()
    assert csv_bytes.startswith(b"\xef\xbb\xbf")
    text = csv_bytes.decode("utf-8-sig")
    assert "Student Name" in text
    assert "Ali Raza" in text

    workbook = repo.export_excel()
    assert workbook
    with pd.ExcelFile(io.BytesIO(workbook)) as book:
        assert book.sheet_names == [
            "Clean_Data",
            "Invalid_Records",
            "Cleaning_Log",
            "Summary",
        ]
        summary = pd.read_excel(book, sheet_name="Summary")
        assert "Metric" in summary.columns

    assert repo.download_name("csv").endswith("_cleaned.csv")
    assert repo.download_name("xlsx").startswith("students_cleaned")


def test_empty_repository_is_safe(empty_repo: SessionRepository) -> None:
    assert empty_repo.ensure_validation() is None
    assert empty_repo.quality() is None
    assert empty_repo.profile() is None
    assert empty_repo.action_stats()["duplicates_removed"] == 0
    assert not empty_repo.summary_frame().empty

    with pytest.raises(ValueError):
        empty_repo.export_csv()
    with pytest.raises(ValueError):
        empty_repo.undo()


def test_switching_excel_sheets() -> None:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame({"Student Name": ["Ali"], "Email": ["a@b.com"]}).to_excel(
            writer, sheet_name="Roster", index=False
        )
        pd.DataFrame({"Student Name": ["Sara"], "Email": ["s@b.com"], "Age": [14]}).to_excel(
            writer, sheet_name="Extra", index=False
        )

    repo = SessionRepository()
    repo.load(buffer.getvalue(), "book.xlsx")
    assert repo.sheet_names == ["Roster", "Extra"]
    assert repo.dataset.columns == 2

    repo.switch_sheet("Extra")
    assert repo.active_sheet == "Extra"
    assert repo.dataset.columns == 3
    assert repo.dataset.working["Student Name"].iloc[0] == "Sara"


def test_widget_key_changes_between_uploads(empty_repo: SessionRepository) -> None:
    empty_repo.load(b"Student Name,Email\nAli,a@b.com\n", "one.csv")
    first = empty_repo.widget_key("preview")
    empty_repo.load(b"Student Name,Email\nSara,s@b.com\n", "two.csv")
    assert empty_repo.widget_key("preview") != first
