"""Central configuration for the Sahulat Data Clean App.

All tunable rules (age range, marks range, upload limits, quality-score
weights) live here so they are never scattered across the UI or cleaners.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

# Project root is two levels above this file: <root>/src/sahulat/config.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DATASET_PATH = PROJECT_ROOT / "datasets" / "sample_students.csv"


@dataclass(frozen=True)
class Settings:
    """Immutable application settings.

    A frozen dataclass is used so a settings object can be passed around
    safely. Use :meth:`with_updates` to create a modified copy.
    """

    app_name: str = "Sahulat Data Clean App"
    tagline: str = "Turn messy student lists into clean, reliable data."
    max_upload_mb: int = 200
    max_rows_warning: int = 100_000
    preview_rows: int = 100
    age_min: int = 5
    age_max: int = 100
    marks_min: float = 0.0
    marks_max: float = 100.0
    max_snapshots: int = 15
    allowed_extensions: tuple[str, ...] = (".csv", ".xlsx", ".xlsm")
    quality_weights: dict[str, float] = field(
        default_factory=lambda: {
            "missing": 25.0,
            "duplicates": 20.0,
            "validation": 25.0,
            "formatting": 20.0,
            "schema": 10.0,
        }
    )

    @property
    def max_upload_bytes(self) -> int:
        """Maximum upload size in bytes."""
        return self.max_upload_mb * 1024 * 1024

    def with_updates(self, **changes: object) -> "Settings":
        """Return a copy of these settings with selected values replaced."""
        return replace(self, **changes)
