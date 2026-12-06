"""Application service for cleaning operations.

The service is the only place that commits a cleaner's result to the dataset,
which keeps the "preview -> apply -> log -> undo" workflow consistent.
"""

from __future__ import annotations

from ..cleaning import DataCleaner, TextOptions
from ..cleaning.base import CleanResult
from ..core.audit import CleaningAction
from ..core.dataset import StudentDataset


class CleaningService:
    """Apply cleaning steps to one :class:`StudentDataset`."""

    def __init__(self, dataset: StudentDataset, cleaner: DataCleaner | None = None) -> None:
        self.dataset = dataset
        self.cleaner = cleaner or DataCleaner()

    def clean_whitespace(self, columns: list[str] | None = None) -> CleaningAction:
        return self._commit(self.cleaner.clean_whitespace(self.dataset.working, columns))

    def standardize_text(self, options: TextOptions) -> CleaningAction:
        return self._commit(self.cleaner.standardize_text(self.dataset.working, options))

    def handle_missing(
        self,
        strategies: dict[str, str],
        bounds: dict[str, tuple[float, float]] | None = None,
    ) -> CleaningAction:
        return self._commit(
            self.cleaner.handle_missing(self.dataset.working, strategies, bounds=bounds)
        )

    def remove_duplicates(
        self, subset: list[str] | None = None, keep: str = "first"
    ) -> CleaningAction:
        return self._commit(
            self.cleaner.remove_duplicates(self.dataset.working, subset=subset, keep=keep)
        )

    def undo(self) -> str | None:
        """Undo the most recent committed cleaning action."""
        return self.dataset.undo()

    def reset(self) -> None:
        """Discard every cleaning action and return to the uploaded data."""
        self.dataset.reset()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------
    def _commit(self, result: CleanResult) -> CleaningAction:
        if result.changed:
            self.dataset.commit(result.frame, result.action)
        return result.action
