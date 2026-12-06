"""Validation of student records."""

from __future__ import annotations

from .age import AgeValidator
from .base import BaseValidator, CheckResult
from .email import EmailValidator, email_reason
from .engine import ValidationEngine, ValidationResult
from .marks import MarksValidator
from .required import RequiredFieldValidator
from .validator import DataValidator

__all__ = [
    "AgeValidator",
    "BaseValidator",
    "CheckResult",
    "DataValidator",
    "EmailValidator",
    "MarksValidator",
    "RequiredFieldValidator",
    "ValidationEngine",
    "ValidationResult",
    "email_reason",
]
