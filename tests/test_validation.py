"""Tests for validation rules and the validation engine."""

from __future__ import annotations

import pandas as pd
import pytest

from sahulat.config import Settings
from sahulat.schema import StudentSchema
from sahulat.validation import DataValidator
from sahulat.validation.age import AgeValidator
from sahulat.validation.email import EmailValidator, email_reason
from sahulat.validation.marks import MarksValidator
from sahulat.validation.required import RequiredFieldValidator


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("a@b.co", None),
        ("ali.raza+tag@example.co.uk", None),
        ("A@B.COM", None),
        ("a@b", "domain has no dot"),
        (" a@b.com ", "leading/trailing"),
        ("a@@b.com", "more than one @"),
        ("a@b..com", "consecutive dots"),
        ("a b@c.com", "contains spaces"),
        ("a@b.c", "invalid domain ending"),
        ("a@-b.com", "invalid characters"),
        ("", None),  # blanks belong to the required-field rule
    ],
)
def test_email_reason(value: str, expected: str | None) -> None:
    reason = email_reason(value)
    if expected is None:
        assert reason is None
    else:
        assert reason is not None and expected in reason


def test_email_validator_counts_rows() -> None:
    series = pd.Series(["a@b.com", "bad", None, "c@d.org"])
    result = EmailValidator("Email").validate(series)
    assert result.invalid == 1
    assert result.checked == 4
    assert result.mask.tolist() == [False, True, False, False]
    assert result.pass_rate == 0.75


def test_required_field_validator() -> None:
    series = pd.Series(["Ali", "", None, "  "])
    result = RequiredFieldValidator("Student Name").validate(series)
    assert result.invalid == 3


def test_age_validator_boundaries_and_types() -> None:
    settings = Settings(age_min=5, age_max=100)
    validator = AgeValidator("Age", settings)
    assert validator.reason(5) is None
    assert validator.reason(100) is None
    assert validator.reason("12") is None
    assert validator.reason(4) is not None
    assert validator.reason(101) is not None
    assert validator.reason(12.5) == "is not a whole number"
    assert validator.reason("ten") == "is not a number"
    assert validator.reason(None) is None


def test_marks_validator_boundaries_and_types() -> None:
    settings = Settings(marks_min=0, marks_max=100)
    validator = MarksValidator("Marks", settings)
    assert validator.reason(0) is None
    assert validator.reason(100) is None
    assert validator.reason("85.5") is None
    assert validator.reason(-1) is not None
    assert validator.reason(101) is not None
    assert validator.reason("abc") == "is not a number"


def test_engine_combines_checks_and_reasons() -> None:
    df = pd.DataFrame(
        {
            "Student Name": ["Ali", "", "Sara", "Bilal"],
            "Email": ["ali@example.com", "bad", "sara@example", "bilal@example.com"],
            "Age": [12, 150, 10, "ten"],
            "Marks": [88, 120, 75, -5],
        }
    )
    schema = StudentSchema()
    result = DataValidator(Settings(), schema).validate(df, schema.map_columns(df.columns))

    assert result.rows == 4
    assert result.invalid_count == 3
    assert result.valid_count == 1
    assert result.count("Required field") == 1
    assert result.count("Email format") == 2
    assert result.count("Age") == 2
    assert result.count("Marks") == 2

    assert "Email:" in result.reasons.loc[1]
    assert "Marks:" in result.reasons.loc[3]
    assert result.invalid_frame["Row"].tolist() == [3, 4, 5]
    assert "Issues" in result.invalid_frame.columns


def test_engine_reports_duplicate_emails_as_warning() -> None:
    df = pd.DataFrame(
        {
            "Student Name": ["Ali", "Sara"],
            "Email": ["shared@example.com", "shared@example.com"],
        }
    )
    result = DataValidator(Settings(), StudentSchema()).validate(df)

    assert result.invalid_count == 0
    assert result.duplicate_email_count == 2
    assert len(result.warning_checks) == 1
    assert result.warning_checks[0].severity == "warning"
    assert "shared by 2" in result.warning_checks[0].reasons.iloc[0]


def test_engine_warns_when_no_student_columns_are_recognised() -> None:
    df = pd.DataFrame({"Foo": ["a"], "Bar": ["b"]})
    result = DataValidator(Settings(), StudentSchema()).validate(df)

    assert result.checks == []
    assert result.invalid_count == 0
    assert any("Required column" in warning for warning in result.warnings)
    assert any("No recognised" in warning for warning in result.warnings)


def test_engine_uses_custom_ranges() -> None:
    df = pd.DataFrame({"Student Name": ["Ali"], "Email": ["a@b.co"], "Marks": [80]})
    result = DataValidator(
        Settings(marks_min=0, marks_max=50), StudentSchema()
    ).validate(df)
    assert result.count("Marks") == 1
