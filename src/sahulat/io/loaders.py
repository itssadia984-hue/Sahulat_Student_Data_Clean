"""File loaders for CSV and Excel workbooks.

Design notes
------------
* The public entry point is :class:`DataLoader`; format-specific work is done
  by :class:`CsvLoader` and :class:`ExcelLoader` (a small Strategy pattern).
* Data is read with ``dtype=object`` so identifiers such as ``001`` are not
  silently converted to numbers.
* Headers are cleaned and de-duplicated, and empty synthetic Excel columns
  are dropped. No data rows are removed here.
"""

from __future__ import annotations

import io
from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd

from ..config import Settings
from ..core.dataset import SourceInfo, StudentDataset
from ..errors import (
    EmptyDatasetError,
    FileTooLargeError,
    LoadError,
    SahulatError,
    UnsupportedFileError,
)
from ..schema import StudentSchema
from .encoding import decode_bytes, detect_delimiter


def _clean_headers(columns: object) -> tuple[list[str], set[str]]:
    """Strip headers, replace blank/``Unnamed`` names and de-duplicate them."""
    cleaned: list[str] = []
    seen: set[str] = set()
    synthesized: set[str] = set()

    for position, original in enumerate(columns, start=1):
        name = str(original).replace("\ufeff", "").strip()
        if not name or name.lower().startswith("unnamed:"):
            name = f"column_{position}"
            synthesized.add(name)

        base = name
        suffix = 2
        while name in seen:
            name = f"{base}_{suffix}"
            suffix += 1

        seen.add(name)
        cleaned.append(name)

    return cleaned, synthesized


def _prepare_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalise headers and drop synthetic columns that contain no data."""
    if frame is None or frame.shape[1] == 0:
        raise EmptyDatasetError("The file contains no columns.")

    names, synthesized = _clean_headers(frame.columns)
    frame = frame.copy()
    frame.columns = names

    empty_synthetic = [col for col in frame.columns if col in synthesized and frame[col].isna().all()]
    if empty_synthetic:
        frame = frame.drop(columns=empty_synthetic)

    if frame.shape[1] == 0:
        raise EmptyDatasetError("The file contains no usable columns.")
    return frame


class BaseLoader(ABC):
    """Common behaviour shared by every file format."""

    def __init__(self, settings: Settings, schema: StudentSchema) -> None:
        self.settings = settings
        self.schema = schema

    @abstractmethod
    def _read(self, raw: bytes, sheet: str | None) -> tuple[pd.DataFrame, str, str | None]:
        """Read *raw* and return ``(frame, encoding, sheet_used)``."""

    def list_sheets(self, raw: bytes, filename: str) -> list[str]:
        """Return available sheet names (empty for CSV)."""
        return []

    def load(self, raw: bytes, filename: str, sheet: str | None = None) -> StudentDataset:
        """Read the file and wrap it in an immutable-original dataset."""
        try:
            frame, encoding, sheet_used = self._read(raw, sheet)
        except SahulatError:
            raise
        except Exception as exc:  # noqa: BLE001 - convert parser errors for the UI
            raise LoadError(
                f"Could not read '{filename}'. The file may be damaged, password-protected "
                "or not a real spreadsheet."
            ) from exc

        frame = _prepare_frame(frame)
        if len(frame) == 0:
            raise EmptyDatasetError("The file contains no data rows.")

        source = SourceInfo(
            filename=filename,
            extension=Path(filename).suffix.lower(),
            sheet=sheet_used,
            encoding=encoding,
            size_mb=round(len(raw) / (1024 * 1024), 3),
        )
        mapping = self.schema.map_columns(frame.columns)
        return StudentDataset(frame, source, mapping, self.settings)


class CsvLoader(BaseLoader):
    """Delimiter-aware CSV loader with encoding fallback."""

    def _read(self, raw: bytes, sheet: str | None) -> tuple[pd.DataFrame, str, str | None]:
        text, encoding = decode_bytes(raw)
        delimiter = detect_delimiter(text)
        try:
            frame = pd.read_csv(
                io.BytesIO(raw),
                sep=delimiter,
                encoding=encoding,
                dtype=object,
                skip_blank_lines=True,
            )
        except UnicodeDecodeError:
            # Some files declare one encoding but contain a few bad bytes.
            frame = pd.read_csv(
                io.BytesIO(raw),
                sep=delimiter,
                encoding=encoding,
                encoding_errors="replace",
                dtype=object,
                skip_blank_lines=True,
            )
        return frame, encoding, None


class ExcelLoader(BaseLoader):
    """Excel loader using openpyxl, with sheet selection."""

    def list_sheets(self, raw: bytes, filename: str) -> list[str]:
        try:
            with pd.ExcelFile(io.BytesIO(raw), engine="openpyxl") as workbook:
                return [str(name) for name in workbook.sheet_names]
        except Exception as exc:  # noqa: BLE001
            raise LoadError(
                f"Could not open '{filename}'. If the workbook is password-protected, "
                "remove the password and try again."
            ) from exc

    def _read(self, raw: bytes, sheet: str | None) -> tuple[pd.DataFrame, str, str | None]:
        with pd.ExcelFile(io.BytesIO(raw), engine="openpyxl") as workbook:
            sheets = [str(name) for name in workbook.sheet_names]
            if not sheets:
                raise EmptyDatasetError("The workbook contains no sheets.")
            chosen = sheet if sheet in sheets else sheets[0]
            frame = pd.read_excel(workbook, sheet_name=chosen, dtype=object)
        return frame, "binary", chosen


class DataLoader:
    """Public facade that picks the right loader for a file."""

    def __init__(self, settings: Settings, schema: StudentSchema) -> None:
        self.settings = settings
        self.schema = schema
        self._loaders: dict[str, BaseLoader] = {
            ".csv": CsvLoader(settings, schema),
            ".xlsx": ExcelLoader(settings, schema),
            ".xlsm": ExcelLoader(settings, schema),
        }

    def _loader_for(self, filename: str) -> BaseLoader:
        extension = Path(filename).suffix.lower()
        if extension not in self.settings.allowed_extensions:
            allowed = ", ".join(self.settings.allowed_extensions)
            raise UnsupportedFileError(
                f"'{extension or 'unknown'}' files are not supported. Please upload {allowed}."
            )
        loader = self._loaders.get(extension)
        if loader is None:  # pragma: no cover - defensive
            raise UnsupportedFileError(f"No loader is registered for '{extension}' files.")
        return loader

    def load(self, raw: bytes, filename: str, sheet: str | None = None) -> StudentDataset:
        """Validate the upload and return a :class:`StudentDataset`."""
        if not raw:
            raise EmptyDatasetError("The uploaded file is empty.")
        if len(raw) > self.settings.max_upload_bytes:
            raise FileTooLargeError(
                f"The file is larger than the {self.settings.max_upload_mb} MB limit."
            )
        loader = self._loader_for(filename)
        return loader.load(raw, filename, sheet)

    def list_sheets(self, raw: bytes, filename: str) -> list[str]:
        """List sheet names for Excel files (empty list for CSV)."""
        loader = self._loader_for(filename)
        return loader.list_sheets(raw, filename)
