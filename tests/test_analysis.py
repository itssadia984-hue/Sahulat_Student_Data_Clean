"""Tests for profiling, duplicate reports and quality scoring."""

from __future__ import annotations

import pandas as pd

from sahulat.config import Settings
from sahulat.core.analyzer import DataAnalyzer
from sahulat.schema import StudentSchema


def test_profile_counts_missing_duplicates_and_formatting() -> None:
    df = pd.DataFrame(
        {
            "Student Name": ["  Ali  Raza ", "Sara Khan", "Sara Khan"],
            "Email": ["ali@example.com", None, None],
        }
    )
    profile = DataAnalyzer(Settings()).profile(df)

    assert profile.rows == 3
    assert profile.columns == 2
    assert profile.missing_cells == 2
    assert profile.duplicate_rows == 1
    assert profile.formatting_issues == 1
    assert profile.missing_pct > 0
    assert profile.memory_kb > 0


def test_profile_tables_have_expected_columns() -> None:
    df = pd.DataFrame({"Student Name": ["Ali"], "Age": ["12"]})
    profile = DataAnalyzer(Settings()).profile(df)

    assert list(profile.dtype_frame().columns) == [
        "Column",
        "Data type",
        "Non-null",
        "Missing",
        "Unique",
        "Sample",
    ]
    assert list(profile.missing_frame().columns) == [
        "Column",
        "Data type",
        "Missing",
        "Missing %",
        "Non-null",
    ]


def test_duplicate_count_and_groups() -> None:
    df = pd.DataFrame(
        {
            "Student Name": ["Ali", "Sara", "Ali", "Bilal"],
            "Email": ["a@b.com", "s@b.com", "a@b.com", "b@b.com"],
        }
    )
    analyzer = DataAnalyzer(Settings())

    assert analyzer.duplicate_count(df, ["Student Name"]) == 1
    groups = analyzer.duplicate_groups(df, ["Student Name"])
    assert len(groups) == 2
    assert "Duplicate Group" in groups.columns
    assert groups["Duplicate Group"].nunique() == 1


def test_quality_score_is_100_for_clean_data() -> None:
    df = pd.DataFrame(
        {"Student Name": ["Ali Raza", "Sara Khan"], "Email": ["a@b.com", "s@b.com"]}
    )
    report = DataAnalyzer(Settings()).quality_report(df, StudentSchema())

    assert report.score == 100.0
    assert report.issues == []
    assert sum(report.breakdown.values()) == 0.0


def test_quality_score_drops_for_messy_data() -> None:
    df = pd.DataFrame(
        {
            "Student Name": ["  ali ", "  ali ", ""],
            "Email": ["bad", "bad", None],
        }
    )
    analyzer = DataAnalyzer(Settings())
    profile = analyzer.profile(df)
    report = analyzer.quality_report(df, StudentSchema())

    assert 0.0 <= report.score < 100.0
    assert report.issues
    assert report.breakdown["Missing values"] > 0
    assert report.breakdown["Duplicate rows"] > 0
    assert report.breakdown["Formatting"] > 0
    assert report.warning_count >= 1
    assert list(report.to_frame().columns) == [
        "Category",
        "Severity",
        "Column",
        "Affected",
        "Finding",
        "Suggested action",
    ]
    assert profile.rows == 3
