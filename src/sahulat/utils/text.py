"""Text helpers used by cleaning, profiling and validation.

The functions here are deliberately small and pure so they are easy to test.
"""

from __future__ import annotations

import re

# Characters that typically sneak into spreadsheets copied from the web or
# from Excel. They are normalised before the general whitespace collapse.
_TRANSLATION = str.maketrans(
    {
        "\u00a0": " ",  # non-breaking space
        "\u1680": " ",
        "\u2000": " ",
        "\u2001": " ",
        "\u2002": " ",
        "\u2003": " ",
        "\u2004": " ",
        "\u2005": " ",
        "\u2006": " ",
        "\u2007": " ",
        "\u2008": " ",
        "\u2009": " ",
        "\u200a": " ",
        "\u202f": " ",
        "\u205f": " ",
        "\u3000": " ",
        "\u200b": "",  # zero-width space
        "\u200c": "",  # zero-width non-joiner
        "\u200d": "",  # zero-width joiner
        "\ufeff": "",  # byte-order mark
        "\t": " ",
        "\n": " ",
        "\r": " ",
    }
)

_MULTI_SPACE = re.compile(r"\s+")


def clean_text(value: object) -> object:
    """Return *value* with invisible characters removed and spaces collapsed.

    Non-string values (numbers, dates, ``None``) are returned unchanged so the
    helper is safe to map over a whole DataFrame column.
    """
    if not isinstance(value, str):
        return value
    text = value.translate(_TRANSLATION)
    return _MULTI_SPACE.sub(" ", text).strip()
