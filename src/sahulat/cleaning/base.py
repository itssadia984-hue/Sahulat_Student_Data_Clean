"""Abstract base class for all cleaning operations.

Every cleaner follows the same contract:

* ``preview()`` estimates how many cells/rows will change (read-only),
* ``apply()`` returns a **new** DataFrame and a log entry.

This Template-Method-style consistency lets the UI show an impact estimate
before the user commits to a change.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import pandas as pd

from ..core.audit import CleaningAction


@dataclass
class CleanResult:
    """The output of a cleaning step."""

    frame: pd.DataFrame
    action: CleaningAction

    @property
    def changed(self) -> bool:
        return self.action.changed


class CleaningStep(ABC):
    """Base class for one reusable cleaning operation."""

    name: str = "Cleaning step"
    description: str = ""

    @abstractmethod
    def preview(self, df: pd.DataFrame, **options: object) -> int:
        """Return an estimate of affected cells/rows without changing data."""

    @abstractmethod
    def apply(self, df: pd.DataFrame, **options: object) -> CleanResult:
        """Return a cleaned copy of *df* and a matching audit entry."""
