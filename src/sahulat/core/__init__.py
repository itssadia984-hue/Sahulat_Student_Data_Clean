"""Core domain objects: dataset state, profiling, audit trail, quality."""

from __future__ import annotations

from .analyzer import DataAnalyzer
from .audit import AuditTrail, CleaningAction
from .dataset import Snapshot, SourceInfo, StudentDataset
from .issues import Issue, QualityReport
from .profiler import ColumnProfile, DatasetProfile, Profiler
from .quality import QualityScorer

__all__ = [
    "AuditTrail",
    "CleaningAction",
    "ColumnProfile",
    "DataAnalyzer",
    "DatasetProfile",
    "Issue",
    "Profiler",
    "QualityReport",
    "QualityScorer",
    "Snapshot",
    "SourceInfo",
    "StudentDataset",
]
