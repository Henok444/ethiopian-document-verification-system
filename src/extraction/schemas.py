from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class NameField:
    """Represents a 3-part Ethiopian Name."""
    first_name: str                        # Personal Name
    father_name: str                       # Father's Name
    grandfather_name: Optional[str] = None # Grandfather's Name
    full_name: str = ""
    confidence: float = 1.0


@dataclass
class DateField:
    """Represents a parsed Ethiopian / Gregorian date."""
    raw_text: str
    gregorian_date: Optional[str] = None   # ISO format YYYY-MM-DD
    ethiopian_date: Optional[str] = None   # DD/MM/YYYY
    is_expired: Optional[bool] = None
    confidence: float = 1.0


@dataclass
class IDField:
    """Represents an ID or Passport number."""
    id_number: Optional[str] = None
    document_type: str = "national_id"     # "national_id", "passport", "kebele"
    is_valid_format: bool = True
    confidence: float = 1.0

@dataclass

class GenderField:
    """Represent gender"""
    gender : Optional[str] = None 
    confidence: float = 1.0 
@dataclass
class ExtractedDocument:
    """Complete parsed entity returned by domain extractors."""
    document_type: str
    name: Optional[NameField] = None
    date_of_birth: Optional[DateField] = None
    date_of_expiry: Optional[DateField] = None
    date_of_issue: Optional[DateField] = None
    additional_names: list[NameField] = field(default_factory=list)  # e.g. co-holders
    id_number: Optional[IDField] = None
    sex: Optional[GenderField] = None
    raw_fields: Dict[str, Any] = field(default_factory=dict)
