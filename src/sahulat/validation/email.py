"""Email address validation.

The goal is to catch genuine data-entry mistakes (missing ``@``, spaces,
missing domain suffix) without pretending to implement the full RFC. Invalid
emails are flagged, never deleted.
"""

from __future__ import annotations

import re

from ..utils.data import is_blank
from ..utils.text import clean_text
from .base import BaseValidator

# Local part, @, domain labels, and a final alphabetic TLD of at least 2 chars.
_EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)


def email_reason(value: object) -> str | None:
    """Return a reason string for an invalid email, or ``None``."""
    if is_blank(value):
        return None

    text = str(value)
    cleaned = clean_text(text)
    if cleaned != text:
        return "has leading/trailing or repeated spaces"

    value_text = str(cleaned)
    if " " in value_text:
        return "contains spaces"
    if value_text.count("@") == 0:
        return "is missing @"
    if value_text.count("@") > 1:
        return "contains more than one @"
    if len(value_text) > 254:
        return "is too long"

    local, domain = value_text.split("@")
    if not local:
        return "has an empty part before @"
    if not domain:
        return "has an empty domain"
    if len(local) > 64:
        return "has a local part longer than 64 characters"
    if local.startswith(".") or local.endswith("."):
        return "has a dot at the edge of the local part"
    if domain.startswith(".") or domain.endswith("."):
        return "has a dot at the edge of the domain"
    if ".." in value_text:
        return "contains consecutive dots"
    if "." not in domain:
        return "domain has no dot (for example, gmail.com)"
    top_level = domain.rsplit(".", 1)[-1]
    if len(top_level) < 2 or not top_level.isalpha():
        return "has an invalid domain ending"
    if not _EMAIL_PATTERN.match(value_text):
        return "has invalid characters or format"
    return None


class EmailValidator(BaseValidator):
    """Validate email structure."""

    check_name = "Email format"

    def reason(self, value: object) -> str | None:
        return email_reason(value)
