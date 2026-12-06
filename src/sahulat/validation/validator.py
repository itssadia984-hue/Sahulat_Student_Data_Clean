"""Public validation facade used by the application layer."""

from __future__ import annotations

import pandas as pd

from ..config import Settings
from ..schema import StudentSchema
from .engine import ValidationEngine, ValidationResult


class DataValidator:
    """Validate a DataFrame against the student schema."""

    def __init__(self, settings: Settings, schema: StudentSchema) -> None:
        self.settings = settings
        self.schema = schema
        self.engine = ValidationEngine(settings, schema)

    def validate(
        self, df: pd.DataFrame, schema_map: dict[str, str] | None = None
    ) -> ValidationResult:
        """Run every applicable rule and return the combined result."""
        return self.engine.run(df, schema_map)
