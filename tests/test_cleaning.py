"""Tests for the cleaning layer."""

from __future__ import annotations

import pandas as pd
import pytest

from sahulat.cleaning import (
    DataCleaner,
    DuplicateHandler,
    MissingValueHandler,
    NameStandardizer,
    TextOptions,
    TextStandardizer,
    WhitespaceCleaner,
)
from sahulat.cleaning.missing import (
    DROP,
    LEAVE,
    MEAN,
    MEDIAN,
    MODE,
    UNKNOWN,
    ZERO,
    strategy_options,
)


# ----------------------------------------------------------------------
# Names and text
# ----------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  ali  raza ", "Ali Raza"),
        ("SARA  khan", "Sara Khan"),
        ("MR. JOHN O'BRIEN", "John O'Brien"),
        ("mcdonald", "McDonald"),
        ("macdonald", "MacDonald"),
        ("anne-marie", "Anne-Marie"),
        ("ali123", "Ali"),
        ("   ", ""),
    ],
)
def test_name_standardizer(raw: str, expected: str) -> None:
    assert NameStandardizer().standardize(raw) == expected


def test_name_standardizer_keeps_non_strings() -> None:
    standardizer = NameStandardizer()
    assert standardizer.standardize(None) is None
    assert standardizer.standardize(42) == 42


def test_whitespace_cleaner_reports_and_does_not_mutate() -> None:
    df = pd.DataFrame({"Name": ["  Ali  Raza ", "Sara Khan"], "Email": [" a@b.com ", "c@d.com"]})
    original = df.copy(deep=True)
    cleaner = WhitespaceCleaner()

    assert cleaner.preview(df) == 2

    result = cleaner.apply(df)
    assert result.action.cells_changed == 2
    assert result.action.rows_affected == 1  # both fixes are on the same row
    assert result.frame.loc[0, "Name"] == "Ali Raza"
    assert result.frame.loc[0, "Email"] == "a@b.com"
    assert df.equals(original), "cleaning must not mutate the input frame"


def test_text_standardizer_combines_names_emails_and_categories() -> None:
    df = pd.DataFrame(
        {
            "Student Name": ["  ali  raza ", "SARA KHAN"],
            "Email": [" ALI@EXAMPLE.COM ", "SARA@EXAMPLE.COM"],
            "Gender": ["m", "FEMALE"],
            "Section": ["a", "b"],
        }
    )
    options = TextOptions(
        name_column="Student Name",
        email_column="Email",
        gender_column="Gender",
        section_column="Section",
    )

    result = TextStandardizer().apply(df, options)

    assert result.frame["Student Name"].tolist() == ["Ali Raza", "Sara Khan"]
    assert result.frame["Email"].tolist() == ["ali@example.com", "sara@example.com"]
    assert result.frame["Gender"].tolist() == ["Male", "Female"]
    assert result.frame["Section"].tolist() == ["A", "B"]
    assert result.action.changed
    assert result.action.cells_changed > 0


def test_text_standardizer_is_noop_on_clean_data() -> None:
    df = pd.DataFrame({"Student Name": ["Ali Raza"], "Email": ["ali@example.com"]})
    options = TextOptions(name_column="Student Name", email_column="Email")
    result = TextStandardizer().apply(df, options)
    assert not result.action.changed
    assert "already consistent" in result.action.summary


# ----------------------------------------------------------------------
# Duplicates
# ----------------------------------------------------------------------
def test_duplicate_handler_preview_and_apply() -> None:
    df = pd.DataFrame(
        {
            "Student Name": ["Ali", "Sara", "Ali", "Ali"],
            "Email": ["a@b.com", "s@b.com", "a@b.com", "a@b.com"],
            "Marks": [80, 90, 80, 85],
        }
    )
    handler = DuplicateHandler()

    assert handler.preview(df, ["Student Name", "Email"]) == 2
    assert handler.preview(df, ["Student Name", "Email"], keep="last") == 2
    assert handler.preview(df) == 1  # rows 0 and 2 are identical

    result = handler.apply(df, ["Student Name", "Email"], keep="first")
    assert len(result.frame) == 2
    assert result.action.rows_affected == 2
    assert "2 duplicate" in result.action.summary


def test_duplicate_handler_without_key_compares_whole_rows() -> None:
    df = pd.DataFrame({"Name": ["Ali", "Ali"], "Marks": [80, 80]})
    result = DuplicateHandler().apply(df)
    assert len(result.frame) == 1
    assert result.action.parameters["subset"] == "all columns"


# ----------------------------------------------------------------------
# Missing values
# ----------------------------------------------------------------------
def test_missing_strategies_for_numeric_and_text() -> None:
    numeric = pd.Series(["12", "14", None], dtype=object)
    percentages = pd.Series(["85%", "90%", None], dtype=object)
    text = pd.Series(["A", None, "B"], dtype=object)
    assert MEAN in strategy_options(numeric)
    assert MEDIAN in strategy_options(numeric)
    assert MEAN in strategy_options(percentages)
    assert UNKNOWN not in strategy_options(numeric)
    assert UNKNOWN in strategy_options(text)
    assert MEAN not in strategy_options(text)


def test_missing_mean_and_clamping() -> None:
    df = pd.DataFrame(
        {
            "Age": ["10", "20", None],
            "Marks": ["90", "120", None],
        }
    )
    result = MissingValueHandler().apply(
        df,
        {"Age": MEAN, "Marks": MEAN},
        bounds={"Marks": (0, 100)},
    )

    assert result.frame.loc[2, "Age"] == 15
    assert result.frame.loc[2, "Marks"] == 100  # 105 clamped to the valid maximum
    assert result.action.parameters["filled_cells"] == 2
    assert result.action.parameters["clamped_to_range"] == ["Marks"]


def test_missing_mode_zero_unknown_and_leave() -> None:
    df = pd.DataFrame(
        {
            "Gender": ["Male", "Male", None],
            "Score": [10, 20, None],
            "City": ["Lahore", "Lahore", None],
            "Age": [10, 20, None],
        }
    )
    handler = MissingValueHandler()

    mode = handler.apply(df, {"Gender": MODE})
    assert mode.frame.loc[2, "Gender"] == "Male"

    zero = handler.apply(df, {"Score": ZERO})
    assert zero.frame.loc[2, "Score"] == 0

    unknown = handler.apply(df, {"City": UNKNOWN})
    assert unknown.frame.loc[2, "City"] == "Unknown"

    left = handler.apply(df, {"Age": LEAVE})
    assert not left.action.changed
    assert pd.isna(left.frame.loc[2, "Age"])


def test_missing_drop_removes_union_of_affected_rows() -> None:
    df = pd.DataFrame({"Age": [10, None, 30], "Marks": [None, 50, 60]})
    result = MissingValueHandler().apply(df, {"Age": DROP, "Marks": DROP})
    assert len(result.frame) == 1
    assert result.action.parameters["rows_dropped"] == 2


def test_missing_handler_skips_columns_without_blanks() -> None:
    df = pd.DataFrame({"Age": [10, 20]})
    result = MissingValueHandler().apply(df, {"Age": MEAN})
    assert not result.action.changed


# ----------------------------------------------------------------------
# Facade
# ----------------------------------------------------------------------
def test_cleaner_builds_text_options_from_schema_map() -> None:
    options = DataCleaner.build_text_options(
        {
            "name": "Student Name",
            "email": "Email",
            "gender": "Gender",
            "section": "Section",
        }
    )
    assert options.name_column == "Student Name"
    assert options.email_column == "Email"
    assert options.standardize_names is True


def test_cleaner_pipeline(messy_frame: pd.DataFrame) -> None:
    cleaner = DataCleaner()
    options = DataCleaner.build_text_options(
        {
            "name": "Student Name",
            "email": "Email",
            "gender": "Gender",
            "section": "Section",
        }
    )

    cleaned = cleaner.standardize_text(messy_frame, options).frame
    deduped = cleaner.remove_duplicates(cleaned, ["Student Name", "Email"]).frame

    assert len(deduped) == 4
    assert deduped["Student Name"].iloc[0] == "Ali Raza"
    assert deduped["Email"].iloc[0] == "ali@example.com"
    assert messy_frame["Student Name"].iloc[0] == "  ali  raza "
