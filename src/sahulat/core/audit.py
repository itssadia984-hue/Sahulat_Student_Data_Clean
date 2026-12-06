"""Cleaning audit trail.

Every change to the working dataset produces one ``CleaningAction``. The
audit trail is what makes the app transparent: the user can see what was
removed, filled or reformatted, and the log can be downloaded with the file.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pandas as pd


@dataclass
class CleaningAction:
    """A record of one applied cleaning operation."""

    step: str
    action: str = ""
    column: str = "—"
    rows_affected: int = 0
    cells_changed: int = 0
    parameters: dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    @property
    def changed(self) -> bool:
        """True when the operation actually modified rows or cells."""
        return self.rows_affected > 0 or self.cells_changed > 0

    def to_row(self) -> dict[str, object]:
        return {
            "Time": self.timestamp,
            "Step": self.step,
            "Column": self.column,
            "Rows affected": self.rows_affected,
            "Cells changed": self.cells_changed,
            "Summary": self.summary,
        }


class AuditTrail:
    """Ordered list of :class:`CleaningAction` objects."""

    def __init__(self) -> None:
        self.entries: list[CleaningAction] = []

    def __len__(self) -> int:
        return len(self.entries)

    def add(self, action: CleaningAction) -> None:
        self.entries.append(action)

    def pop(self) -> CleaningAction | None:
        return self.entries.pop() if self.entries else None

    def clear(self) -> None:
        self.entries.clear()

    def to_frame(self) -> pd.DataFrame:
        columns = ["Time", "Step", "Column", "Rows affected", "Cells changed", "Summary"]
        if not self.entries:
            return pd.DataFrame(columns=columns)
        return pd.DataFrame([entry.to_row() for entry in self.entries], columns=columns)
