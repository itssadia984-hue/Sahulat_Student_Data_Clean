"""Dataset container that preserves the original upload.

``StudentDataset`` owns three things:

* ``raw``     – an untouched copy of the uploaded data (used for comparison),
* ``working`` – the cleaned copy the user is building,
* ``audit``   – a log of every change, with snapshots for undo.

Cleaning code never mutates ``raw``; it returns a new DataFrame which is
committed through :meth:`StudentDataset.commit`. That single rule is what
makes the whole application safe.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from ..config import Settings
from ..errors import EmptyDatasetError
from .audit import AuditTrail, CleaningAction


@dataclass(frozen=True)
class SourceInfo:
    """Metadata about the uploaded file."""

    filename: str
    extension: str
    sheet: str | None
    encoding: str
    size_mb: float
    uploaded_at: str = ""


@dataclass
class Snapshot:
    """A saved version of the working DataFrame, used by undo."""

    label: str
    frame: pd.DataFrame


class StudentDataset:
    """Stateful wrapper around the uploaded and cleaned DataFrames."""

    def __init__(
        self,
        raw: pd.DataFrame,
        source: SourceInfo,
        schema_map: dict[str, str],
        settings: Settings | None = None,
    ) -> None:
        if not isinstance(raw, pd.DataFrame):
            raise EmptyDatasetError("The uploaded file did not produce a data table.")
        if raw.shape[1] == 0:
            raise EmptyDatasetError("The file contains no columns.")
        if len(raw) == 0:
            raise EmptyDatasetError("The file contains no data rows.")

        self._settings = settings or Settings()
        self.raw: pd.DataFrame = raw.copy(deep=True)
        self.working: pd.DataFrame = raw.copy(deep=True)
        self.source = source
        self.schema_map: dict[str, str] = dict(schema_map)
        self.audit = AuditTrail()
        self.created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._snapshots: list[Snapshot] = []

    # ------------------------------------------------------------------
    # Read-only properties (encapsulation)
    # ------------------------------------------------------------------
    @property
    def rows(self) -> int:
        return int(len(self.working))

    @property
    def columns(self) -> int:
        return int(self.working.shape[1])

    @property
    def column_names(self) -> list[str]:
        return [str(c) for c in self.working.columns]

    @property
    def can_undo(self) -> bool:
        return bool(self._snapshots)

    @property
    def has_changes(self) -> bool:
        return bool(self.audit.entries)

    @property
    def undo_label(self) -> str | None:
        return self._snapshots[-1].label if self._snapshots else None

    # ------------------------------------------------------------------
    # Mutation API
    # ------------------------------------------------------------------
    def commit(self, frame: pd.DataFrame, action: CleaningAction) -> None:
        """Replace the working frame and record the action.

        A snapshot of the previous working frame is stored first, so the
        operation can be undone. Snapshots are capped to avoid runaway memory
        use on very large files.
        """
        if not isinstance(frame, pd.DataFrame):
            raise TypeError("A cleaning step must return a pandas DataFrame.")

        self._snapshots.append(Snapshot(label=action.step, frame=self.working.copy(deep=True)))
        if len(self._snapshots) > self._settings.max_snapshots:
            self._snapshots.pop(0)

        self.working = frame if frame is not self.working else frame.copy(deep=True)
        self.audit.add(action)

    def undo(self) -> str | None:
        """Restore the previous working frame. Returns the step label."""
        if not self._snapshots:
            return None
        snapshot = self._snapshots.pop()
        self.working = snapshot.frame
        self.audit.pop()
        return snapshot.label

    def reset(self) -> None:
        """Discard all cleaning and return to the original upload."""
        self.working = self.raw.copy(deep=True)
        self.audit.clear()
        self._snapshots.clear()

    def working_copy(self) -> pd.DataFrame:
        """A defensive copy for external callers."""
        return self.working.copy(deep=True)

    def raw_copy(self) -> pd.DataFrame:
        """A defensive copy of the original upload."""
        return self.raw.copy(deep=True)
