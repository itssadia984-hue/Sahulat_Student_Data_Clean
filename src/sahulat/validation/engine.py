"""Validation engine.

Runs the applicable validators for the mapped student columns, then merges
their per-row reasons into a single invalid-records table. Duplicate emails
and duplicate IDs are reported as warnings because they are quality problems
but not necessarily malformed records.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from ..config import Settings
from ..schema import StudentSchema
from ..utils.data import blank_mask
from ..utils.text import clean_text
from .age import AgeValidator
from .base import CheckResult
from .email import EmailValidator
from .marks import MarksValidator
from .required import RequiredFieldValidator


@dataclass
class ValidationResult:
    """Everything the UI needs to display validation outcomes."""

    checks: list[CheckResult]
    invalid_mask: pd.Series
    reasons: pd.Series
    invalid_frame: pd.DataFrame
    rows: int
    invalid_count: int
    warnings: list[str] = field(default_factory=list)

    @property
    def error_checks(self) -> list[CheckResult]:
        return [check for check in self.checks if check.severity == "error"]

    @property
    def warning_checks(self) -> list[CheckResult]:
        return [check for check in self.checks if check.severity == "warning"]

    @property
    def valid_count(self) -> int:
        return max(self.rows - self.invalid_count, 0)

    def count(self, check_name: str) -> int:
        for check in self.checks:
            if check.check == check_name:
                return int(check.invalid)
        return 0

    @property
    def counts(self) -> dict[str, int]:
        return {check.check: int(check.invalid) for check in self.checks}

    @property
    def duplicate_email_count(self) -> int:
        return self.count("Duplicate email")

    def check_frame(self) -> pd.DataFrame:
        columns = ["Check", "Column", "Severity", "Rows checked", "Invalid", "Examples"]
        if not self.checks:
            return pd.DataFrame(columns=columns)
        return pd.DataFrame([check.to_row() for check in self.checks], columns=columns)


class ValidationEngine:
    """Compose validators and build one invalid-record report."""

    def __init__(self, settings: Settings, schema: StudentSchema) -> None:
        self.settings = settings
        self.schema = schema

    def run(self, df: pd.DataFrame, schema_map: dict[str, str] | None = None) -> ValidationResult:
        mapping = schema_map if schema_map is not None else self.schema.map_columns(df.columns)
        checks: list[CheckResult] = []
        warnings: list[str] = []

        missing_required = self.schema.missing_required(df.columns)
        if missing_required:
            warnings.append(
                "Required column(s) not recognised: " + ", ".join(missing_required)
            )

        # Required fields -------------------------------------------------
        for canonical in ("name", "email"):
            column = mapping.get(canonical)
            if column and column in df.columns:
                checks.append(RequiredFieldValidator(column, self.settings).validate(df[column]))

        # Format checks ---------------------------------------------------
        email_column = mapping.get("email")
        if email_column and email_column in df.columns:
            checks.append(EmailValidator(email_column, self.settings).validate(df[email_column]))

        age_column = mapping.get("age")
        if age_column and age_column in df.columns:
            checks.append(AgeValidator(age_column, self.settings).validate(df[age_column]))

        marks_column = mapping.get("marks")
        if marks_column and marks_column in df.columns:
            checks.append(MarksValidator(marks_column, self.settings).validate(df[marks_column]))

        # Duplicate warnings ---------------------------------------------
        if email_column and email_column in df.columns:
            duplicate_email = self._duplicate_check(
                df, email_column, "Duplicate email", "warning"
            )
            if duplicate_email is not None:
                checks.append(duplicate_email)

        id_column = mapping.get("student_id")
        if id_column and id_column in df.columns:
            duplicate_id = self._duplicate_check(df, id_column, "Duplicate student ID", "warning")
            if duplicate_id is not None:
                checks.append(duplicate_id)

        if not checks:
            warnings.append(
                "No recognised student columns were found. Rename your headings or add "
                "name/email/age/marks columns to enable validation."
            )

        # Combine error masks --------------------------------------------
        error_checks = [check for check in checks if check.severity == "error"]
        invalid_mask = pd.Series(False, index=df.index, dtype=bool)
        for check in error_checks:
            invalid_mask = invalid_mask | check.mask

        reasons = pd.Series("", index=df.index, dtype=object)
        for check in error_checks:
            if check.invalid == 0:
                continue
            for index in df.index[check.mask]:
                text = check.reasons.loc[index]
                if not isinstance(text, str) or not text:
                    continue
                piece = f"{check.column}: {text}"
                existing = reasons.loc[index]
                reasons.loc[index] = f"{existing}; {piece}" if existing else piece

        invalid_count = int(invalid_mask.sum())
        invalid_frame = self._build_invalid_frame(df, invalid_mask, reasons)

        return ValidationResult(
            checks=checks,
            invalid_mask=invalid_mask,
            reasons=reasons,
            invalid_frame=invalid_frame,
            rows=int(len(df)),
            invalid_count=invalid_count,
            warnings=warnings,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _duplicate_check(
        df: pd.DataFrame, column: str, label: str, severity: str
    ) -> CheckResult | None:
        values = df[column].map(
            lambda value: clean_text(value).lower() if isinstance(value, str) else value
        )
        non_blank = ~blank_mask(values)
        try:
            duplicated = values.duplicated(keep=False) & non_blank
            counts = values.value_counts()
        except (TypeError, ValueError):
            return None

        invalid = int(duplicated.sum())
        if invalid == 0:
            return None

        reasons = pd.Series(None, index=df.index, dtype=object)
        examples: list[str] = []
        for index in df.index[duplicated]:
            value = values.loc[index]
            try:
                shared = int(counts.get(value, 1))
            except (TypeError, ValueError):
                shared = 1
            reasons.loc[index] = f"is shared by {shared} records"
            if len(examples) < 3:
                examples.append(str(value)[:40])

        return CheckResult(
            check=label,
            column=column,
            severity=severity,
            checked=int(non_blank.sum()),
            invalid=invalid,
            reasons=reasons,
            mask=duplicated.astype(bool),
            examples=examples,
        )

    @staticmethod
    def _build_invalid_frame(
        df: pd.DataFrame, invalid_mask: pd.Series, reasons: pd.Series
    ) -> pd.DataFrame:
        row_label = "Row" if "Row" not in df.columns else "Source row"
        issue_label = "Issues" if "Issues" not in df.columns else "Validation issues"
        columns = [row_label, *[str(c) for c in df.columns], issue_label]

        if not bool(invalid_mask.any()):
            return pd.DataFrame(columns=columns)

        invalid = df.loc[invalid_mask].copy(deep=True)
        row_numbers = []
        for position, index in enumerate(invalid.index):
            try:
                row_numbers.append(int(index) + 2)  # +1 data row, +1 header row
            except (TypeError, ValueError):
                row_numbers.append(position + 2)
        invalid.insert(0, row_label, row_numbers)
        invalid[issue_label] = reasons.loc[invalid_mask].to_numpy()
        return invalid
