"""Application service for validation."""

from __future__ import annotations

import pandas as pd

from ..config import Settings
from ..core.dataset import StudentDataset
from ..schema import StudentSchema
from ..validation import DataValidator, ValidationResult


class ValidationService:
    """Validate the raw or working frame of a dataset."""

    def __init__(self, settings: Settings, schema: StudentSchema) -> None:
        self.settings = settings
        self.schema = schema
        self.validator = DataValidator(settings, schema)

    def validate_dataset(self, dataset: StudentDataset) -> ValidationResult:
        return self.validator.validate(dataset.working, dataset.schema_map)

    def validate_frame(
        self, frame: pd.DataFrame, schema_map: dict[str, str] | None = None
    ) -> ValidationResult:
        return self.validator.validate(frame, schema_map)
