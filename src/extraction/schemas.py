"""Values extracted from a document."""

from dataclasses import dataclass, field


@dataclass
class NameField:
    """A person's name: personal, father's, and grandfather's name."""

    first_name: str
    father_name: str
    grandfather_name: str | None = None
    full_name: str = ""
    confidence: float = 1.0


@dataclass
class DateField:
    raw_text: str
    gregorian_date: str | None = None  # YYYY-MM-DD
    ethiopian_date: str | None = None  # DD/MM/YYYY, when the date is Ethiopian
    confidence: float = 1.0


@dataclass
class IDField:
    id_number: str
    id_format: str  # "fayda_fin" (12 digits), "kebele" (NUMBER/YEAR), or "other"
    confidence: float = 1.0

    @property
    def is_valid_format(self) -> bool:
        return self.id_format != "other"


@dataclass
class GenderField:
    gender: str | None  # "male" | "female" | None when unreadable
    confidence: float = 1.0


Parsed = NameField | DateField | IDField | GenderField


@dataclass
class FieldValue:
    """One extracted field: what was read, where from, and its parsed form."""

    field: str
    value: str | None  # display value; None when the field was not found
    confidence: float = 0.0
    raw_text: str = ""  # OCR text the value came from
    source: str = ""  # e.g. "line 12", "template box", "derived from issue_date"
    parsed: Parsed | None = None
    additional: list[NameField] = field(default_factory=list)  # e.g. co-holders

    @property
    def found(self) -> bool:
        return self.value is not None
