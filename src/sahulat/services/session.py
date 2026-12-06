"""Session state holder shared by the Streamlit UI.

``SessionRepository`` is plain Python (no Streamlit import) so it can be
tested. It owns the current dataset, cached profiles, validation results and
the before/after summary. The UI never manipulates DataFrames directly.
"""

from __future__ import annotations

import hashlib
from typing import Any

import pandas as pd

from ..cleaning import DataCleaner, TextOptions
from ..config import Settings
from ..core.analyzer import DataAnalyzer
from ..core.audit import CleaningAction
from ..core.dataset import StudentDataset
from ..core.issues import QualityReport
from ..core.profiler import DatasetProfile
from ..io import DataExporter, DataLoader
from ..schema import StudentSchema
from ..validation import ValidationResult
from .cleaning_service import CleaningService
from .validation_service import ValidationService


class SessionRepository:
    """Everything the app knows about the current upload."""

    def __init__(
        self,
        settings: Settings | None = None,
        schema: StudentSchema | None = None,
    ) -> None:
        self.settings = settings or Settings()
        self.schema = schema or StudentSchema()
        self._build_services()

        self.dataset: StudentDataset | None = None
        self.raw_bytes: bytes | None = None
        self.file_name: str = ""
        self.file_digest: str = ""
        self.sheet_names: list[str] = []
        self.active_sheet: str | None = None

        self.before_profile: DatasetProfile | None = None
        self.before_validation: ValidationResult | None = None
        self.validation_result: ValidationResult | None = None

    # ------------------------------------------------------------------
    # Services
    # ------------------------------------------------------------------
    def _build_services(self) -> None:
        self.loader = DataLoader(self.settings, self.schema)
        self.analyzer = DataAnalyzer(self.settings)
        self.cleaner = DataCleaner()
        self.exporter = DataExporter()
        self.validation_service = ValidationService(self.settings, self.schema)

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------
    def load(self, raw: bytes, filename: str, sheet: str | None = None) -> StudentDataset:
        """Load a new upload and reset all derived state."""
        dataset = self.loader.load(raw, filename, sheet)
        self.raw_bytes = raw
        self.file_name = filename
        self.file_digest = hashlib.sha256(raw).hexdigest()
        self.sheet_names = self.loader.list_sheets(raw, filename)
        self._activate(dataset)
        return dataset

    def switch_sheet(self, sheet: str) -> StudentDataset:
        """Reload the current workbook with a different sheet."""
        if self.raw_bytes is None or not self.file_name:
            raise ValueError("No workbook is loaded.")
        dataset = self.loader.load(self.raw_bytes, self.file_name, sheet)
        self._activate(dataset)
        return dataset

    def _activate(self, dataset: StudentDataset) -> None:
        self.dataset = dataset
        self.active_sheet = dataset.source.sheet
        self.before_profile = self.analyzer.profile(dataset.raw)
        self.before_validation = self.validation_service.validate_frame(
            dataset.raw, dataset.schema_map
        )
        self.validation_result = None

    # ------------------------------------------------------------------
    # Cleaning
    # ------------------------------------------------------------------
    def _cleaning_service(self) -> CleaningService:
        if self.dataset is None:
            raise ValueError("No dataset is loaded.")
        return CleaningService(self.dataset, self.cleaner)

    def clean_whitespace(self, columns: list[str] | None = None) -> CleaningAction:
        action = self._cleaning_service().clean_whitespace(columns)
        self._invalidate_validation()
        return action

    def standardize_text(self, options: TextOptions) -> CleaningAction:
        action = self._cleaning_service().standardize_text(options)
        self._invalidate_validation()
        return action

    def handle_missing(self, strategies: dict[str, str]) -> CleaningAction:
        bounds: dict[str, tuple[float, float]] = {}
        if self.dataset is not None:
            age_column = self.dataset.schema_map.get("age")
            marks_column = self.dataset.schema_map.get("marks")
            if age_column:
                bounds[age_column] = (self.settings.age_min, self.settings.age_max)
            if marks_column:
                bounds[marks_column] = (self.settings.marks_min, self.settings.marks_max)
        action = self._cleaning_service().handle_missing(strategies, bounds)
        self._invalidate_validation()
        return action

    def remove_duplicates(
        self, subset: list[str] | None = None, keep: str = "first"
    ) -> CleaningAction:
        action = self._cleaning_service().remove_duplicates(subset, keep)
        self._invalidate_validation()
        return action

    def undo(self) -> str | None:
        label = self._cleaning_service().undo()
        if label:
            self._invalidate_validation()
        return label

    def reset_cleaning(self) -> None:
        self._cleaning_service().reset()
        self._invalidate_validation()

    def _invalidate_validation(self) -> None:
        self.validation_result = None

    # ------------------------------------------------------------------
    # Validation & quality
    # ------------------------------------------------------------------
    def ensure_validation(self, force: bool = False) -> ValidationResult | None:
        """Return cached validation, running it lazily when needed."""
        if self.dataset is None:
            return None
        if force or self.validation_result is None:
            self.validation_result = self.validation_service.validate_dataset(self.dataset)
        return self.validation_result

    def quality(self) -> QualityReport | None:
        if self.dataset is None:
            return None
        return self.analyzer.quality_report(
            self.dataset.working,
            self.schema,
            self.dataset.schema_map,
            self.ensure_validation(),
        )

    def quality_before(self) -> QualityReport | None:
        if self.dataset is None or self.before_profile is None:
            return None
        return self.analyzer.quality_report(
            self.dataset.raw,
            self.schema,
            self.dataset.schema_map,
            self.before_validation,
        )

    def profile(self) -> DatasetProfile | None:
        if self.dataset is None:
            return None
        return self.analyzer.profile(self.dataset.working)

    # ------------------------------------------------------------------
    # Summary / export
    # ------------------------------------------------------------------
    def action_stats(self) -> dict[str, int]:
        """Aggregate cleaning effects from the audit trail."""
        stats = {
            "duplicates_removed": 0,
            "missing_filled": 0,
            "rows_dropped": 0,
            "whitespace_fixed": 0,
            "names_fixed": 0,
        }
        if self.dataset is None:
            return stats

        for action in self.dataset.audit.entries:
            if action.step == "Remove duplicates":
                stats["duplicates_removed"] += action.rows_affected
            elif action.step == "Handle missing values":
                stats["missing_filled"] += int(action.parameters.get("filled_cells", 0))
                stats["rows_dropped"] += int(action.parameters.get("rows_dropped", 0))
            elif action.step == "Clean extra spaces":
                stats["whitespace_fixed"] += action.cells_changed
            elif action.step == "Standardize text":
                stats["whitespace_fixed"] += int(action.parameters.get("whitespace_cells", 0))
                stats["names_fixed"] += int(action.parameters.get("names_fixed", 0))
        return stats

    def summary_frame(self) -> pd.DataFrame:
        """Before/after comparison table for the UI and Excel export."""
        if self.dataset is None or self.before_profile is None:
            return self.exporter.summary_frame(
                _empty_profile(), _empty_profile(), 0.0, 0.0, {}, 0
            )

        after_profile = self.profile() or _empty_profile()
        validation = self.ensure_validation()
        quality_before = self._score(self.before_profile, self.before_validation)
        quality_after = self._score(after_profile, validation)
        return self.exporter.summary_frame(
            self.before_profile,
            after_profile,
            quality_before,
            quality_after,
            self.action_stats(),
            int(validation.invalid_count) if validation else 0,
            int(self.before_validation.invalid_count)
            if self.before_validation is not None
            else None,
        )

    def _score(self, profile: DatasetProfile, validation: ValidationResult | None) -> float:
        if self.dataset is None:
            return 0.0
        invalid_ratio = (
            validation.invalid_count / profile.rows
            if validation is not None and profile.rows
            else 0.0
        )
        coverage = self.schema.coverage(self.dataset.raw.columns)
        score, _ = self.analyzer.scorer.score(profile, coverage, invalid_ratio)
        return score

    def export_csv(self) -> bytes:
        if self.dataset is None:
            raise ValueError("No dataset is loaded.")
        clean = self.dataset.working_copy().reset_index(drop=True)
        return self.exporter.to_csv(clean)

    def export_excel(self) -> bytes:
        if self.dataset is None:
            raise ValueError("No dataset is loaded.")
        validation = self.ensure_validation()
        clean = self.dataset.working_copy().reset_index(drop=True)
        invalid = (
            validation.invalid_frame.copy() if validation is not None else pd.DataFrame()
        )
        return self.exporter.to_excel(
            clean,
            invalid,
            self.dataset.audit.to_frame(),
            self.summary_frame(),
        )

    def download_name(self, extension: str) -> str:
        return self.exporter.filename(self.file_name, extension)

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------
    def update_settings(self, **changes: Any) -> None:
        """Update settings and rebuild the services that depend on them."""
        self.settings = self.settings.with_updates(**changes)
        self._build_services()
        if self.dataset is not None:
            self.before_validation = self.validation_service.validate_frame(
                self.dataset.raw, self.dataset.schema_map
            )
            self.validation_result = None

    # ------------------------------------------------------------------
    # Widget helpers
    # ------------------------------------------------------------------
    def widget_key(self, name: str) -> str:
        """A stable key that changes when a new file is uploaded."""
        return f"{name}_{self.file_digest[:10]}"


def _empty_profile() -> DatasetProfile:
    return DatasetProfile(
        rows=0,
        columns=0,
        column_names=(),
        dtypes={},
        missing_cells=0,
        missing_pct=0.0,
        duplicate_rows=0,
        formatting_issues=0,
        non_null_cells=0,
        memory_kb=0.0,
    )
