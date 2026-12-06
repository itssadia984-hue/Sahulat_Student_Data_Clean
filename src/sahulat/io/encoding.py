"""CSV encoding and delimiter detection.

Spreadsheet exports arrive in many encodings. Trying a short, ordered list of
common encodings is more reliable (and dependency-free) than guessing.
"""

from __future__ import annotations

import csv

# utf-8-sig first: it removes a UTF-8 BOM if present and behaves like utf-8.
_ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")


def decode_bytes(raw: bytes) -> tuple[str, str]:
    """Decode *raw* using the first encoding that works.

    Returns ``(text, encoding_name)``. ``latin-1`` accepts every byte, so this
    never fails, but replacement counting is left to the caller.
    """
    for encoding in _ENCODINGS:
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace"), "latin-1 (with replacements)"


def detect_delimiter(text: str) -> str:
    """Guess the CSV delimiter from the first few lines."""
    sample = "\n".join(text.splitlines()[:30])
    if not sample.strip():
        return ","
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;|\t").delimiter
    except csv.Error:
        return ","
