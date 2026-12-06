"""Typed application exceptions.

Using a small exception hierarchy lets the UI show friendly messages while
still allowing the underlying cause to be chained for debugging.
"""

from __future__ import annotations


class SahulatError(Exception):
    """Base class for every expected application error."""


class UnsupportedFileError(SahulatError):
    """Raised when a file extension is not supported."""


class FileTooLargeError(SahulatError):
    """Raised when an upload exceeds the configured size limit."""


class EmptyDatasetError(SahulatError):
    """Raised when a file contains no usable rows or columns."""


class LoadError(SahulatError):
    """Raised when a supported file cannot be parsed."""


class CleaningError(SahulatError):
    """Raised when a cleaning step cannot be applied."""


class ValidationError(SahulatError):
    """Raised when validation cannot run on the current dataset."""


class ExportError(SahulatError):
    """Raised when the cleaned dataset cannot be exported."""
