"""Expected student schema and header mapping.

Real spreadsheets use many different column names ("Student Name", "Full
Name", "Name of Student"). ``StudentSchema`` maps those aliases onto a small
set of canonical names so the rest of the app can work consistently.
"""

from __future__ import annotations

from dataclasses import dataclass


def normalize_header(text: object) -> str:
    """Lower-case a header and keep only letters/digits.

    ``"Student Name "`` and ``"student_name"`` both become ``"studentname"``.
    Unicode letters are kept so non-English headings still map correctly.
    """
    return "".join(ch for ch in str(text).lower() if ch.isalnum())


@dataclass(frozen=True)
class ColumnSpec:
    """Description of one expected column."""

    name: str
    aliases: tuple[str, ...] = ()
    kind: str = "text"
    required: bool = False
    description: str = ""


# The canonical roster used by cleaning and validation. Only ``name`` and
# ``email`` are required; a marks sheet without an email address can still be
# inspected, cleaned and exported.
DEFAULT_COLUMNS: tuple[ColumnSpec, ...] = (
    ColumnSpec(
        "student_id",
        (
            "student id",
            "id",
            "roll no",
            "roll number",
            "roll",
            "reg no",
            "registration no",
            "admission no",
            "enrollment no",
            "sr no",
            "sno",
        ),
        "text",
        False,
        "Unique student identifier (kept as text so leading zeros survive).",
    ),
    ColumnSpec(
        "name",
        ("student name", "full name", "name of student", "candidate name", "pupil name"),
        "text",
        True,
        "Student full name.",
    ),
    ColumnSpec(
        "email",
        ("email", "email address", "email id", "mail", "student email"),
        "text",
        True,
        "Student email address.",
    ),
    ColumnSpec(
        "age",
        ("age", "student age", "age years"),
        "integer",
        False,
        "Age in whole years.",
    ),
    ColumnSpec(
        "class",
        ("class", "grade", "standard", "std", "class name"),
        "category",
        False,
        "Class / grade.",
    ),
    ColumnSpec(
        "section",
        ("section", "sec", "division"),
        "category",
        False,
        "Section within the class.",
    ),
    ColumnSpec(
        "marks",
        (
            "marks",
            "score",
            "total marks",
            "obtained marks",
            "marks obtained",
            "percentage",
            "result",
        ),
        "float",
        False,
        "Marks or percentage.",
    ),
    ColumnSpec(
        "gender",
        ("gender", "sex"),
        "category",
        False,
        "Gender.",
    ),
    ColumnSpec(
        "phone",
        (
            "phone",
            "mobile",
            "contact",
            "phone number",
            "mobile number",
            "contact no",
            "whatsapp",
        ),
        "text",
        False,
        "Contact number (kept as text).",
    ),
)


class StudentSchema:
    """A registry of :class:`ColumnSpec` objects plus header-mapping logic."""

    def __init__(self, specs: tuple[ColumnSpec, ...] | list[ColumnSpec] | None = None) -> None:
        self.specs: list[ColumnSpec] = list(specs) if specs is not None else list(DEFAULT_COLUMNS)

    # ------------------------------------------------------------------
    # Lookups
    # ------------------------------------------------------------------
    def spec(self, canonical_name: str) -> ColumnSpec | None:
        """Return the spec for *canonical_name* (or ``None``)."""
        for spec in self.specs:
            if spec.name == canonical_name:
                return spec
        return None

    @property
    def required_names(self) -> list[str]:
        return [spec.name for spec in self.specs if spec.required]

    @property
    def names(self) -> list[str]:
        return [spec.name for spec in self.specs]

    # ------------------------------------------------------------------
    # Mapping
    # ------------------------------------------------------------------
    def map_columns(self, columns: object) -> dict[str, str]:
        """Map canonical names to the actual columns in a DataFrame.

        The first matching column wins for each canonical field, and a column
        is never reused for two fields.
        """
        lookup: dict[str, str] = {}
        for column in columns:
            lookup.setdefault(normalize_header(column), str(column))

        mapping: dict[str, str] = {}
        used: set[str] = set()
        for spec in self.specs:
            candidates = (spec.name, *spec.aliases)
            for candidate in candidates:
                actual = lookup.get(normalize_header(candidate))
                if actual is not None and actual not in used:
                    mapping[spec.name] = actual
                    used.add(actual)
                    break
        return mapping

    def missing_required(self, columns: object) -> list[str]:
        """Return required canonical names that could not be mapped."""
        mapping = self.map_columns(columns)
        return [name for name in self.required_names if name not in mapping]

    def coverage(self, columns: object) -> float:
        """Fraction of required fields that are present (0.0 – 1.0)."""
        required = self.required_names
        if not required:
            return 1.0
        mapping = self.map_columns(columns)
        found = sum(1 for name in required if name in mapping)
        return found / len(required)
