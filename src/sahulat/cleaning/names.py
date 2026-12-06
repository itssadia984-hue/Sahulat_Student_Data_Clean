"""Student-name standardisation.

Name cleaning is deliberately conservative: fix spacing, casing and obvious
noise, but never try to guess a "correct" spelling. Titles are removed, digits
and stray punctuation are dropped, and common prefixes such as ``Mc`` and
``Mac`` are restored. Unicode letters are preserved.
"""

from __future__ import annotations

import re

import pandas as pd

from ..utils.text import clean_text


class NameStandardizer:
    """Turn messy name strings into consistent Title Case names."""

    HONORIFICS = re.compile(r"^(?:mr|mrs|ms|miss|dr|prof|sir|madam)\.?\s+", re.IGNORECASE)
    _MC = re.compile(r"\bMc([a-z])")
    _MAC = re.compile(r"\bMac([a-z])")
    _APOSTROPHE = re.compile(r"\b([OD])'([a-z])")

    def standardize(self, value: object) -> object:
        """Standardize one value. Non-strings are returned unchanged."""
        if not isinstance(value, str):
            return value

        text = clean_text(value)
        if not text:
            return text

        text = self.HONORIFICS.sub("", text).strip()

        # Keep letters (any language), spaces, dots, apostrophes and hyphens.
        text = "".join(ch if (ch.isalpha() or ch in " .'-") else " " for ch in text)
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            return ""

        text = text.title()
        text = self._MC.sub(lambda match: "Mc" + match.group(1).upper(), text)
        text = self._MAC.sub(lambda match: "Mac" + match.group(1).upper(), text)
        text = self._APOSTROPHE.sub(
            lambda match: f"{match.group(1)}'{match.group(2).upper()}", text
        )
        return text

    def standardize_series(self, series: pd.Series) -> pd.Series:
        """Apply :meth:`standardize` to every value in a column."""
        return series.map(self.standardize)
