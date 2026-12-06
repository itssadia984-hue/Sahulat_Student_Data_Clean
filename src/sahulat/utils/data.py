"""Data-oriented helpers shared by profiling, cleaning and validation."""

from __future__ import annotations

import math

import pandas as pd

from .text import clean_text


def is_blank(value: object) -> bool:
    """Return ``True`` for ``None``, ``NaN``/``NaT`` and whitespace-only text."""
    if value is None:
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass
    return isinstance(value, str) and value.strip() == ""


def blank_mask(series: pd.Series) -> pd.Series:
    """Boolean mask marking missing values **and** empty/blank strings.

    Pandas only treats real nulls as missing. Spreadsheets frequently contain
    cells that look empty but hold a space, so those are included as well.
    """
    mask = series.isna()
    try:
        stripped = series.astype("string").str.strip()
        mask = mask | stripped.eq("").fillna(False)
    except (TypeError, ValueError, AttributeError):
        # Exotic dtypes (lists, dicts) simply fall back to the null check.
        pass
    return mask.astype(bool)


def looks_numeric(series: pd.Series, threshold: float = 0.8) -> bool:
    """Heuristically decide whether a column holds numbers.

    This matters because uploaded CSV/Excel data is read as ``object`` to
    preserve IDs such as ``001``. A stored-as-text column still deserves
    numeric options (mean/median) when most of its non-blank values parse.
    """
    values = series[~blank_mask(series)]
    if values.empty:
        return False
    parsed = values.map(parse_number)
    return float(parsed.notna().mean()) >= threshold


def parse_number(value: object) -> float | None:
    """Parse a number from common spreadsheet formats.

    Accepts ``"1,250"``, ``" 85 "``, ``"85%"`` and numeric types. Returns
    ``None`` when the value is not a finite number.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = clean_text(value)
        if not isinstance(text, str):
            return None
        text = text.replace(",", "").replace("_", "")
        if text.endswith("%"):
            text = text[:-1].strip()
        try:
            number = float(text)
        except ValueError:
            return None
    if not math.isfinite(number):
        return None
    return number
