"""Ethiopian Domain Extractors: 3-part names, dual calendars, and document IDs."""
from .date import parse_national_id_date_en
from .document import extract_national_id
from .gender import parse_gender_from_national_id
from .id_number import parse_national_id_number
from .name import parse_name_from_national_id
from .schemas import DateField, ExtractedDocument, GenderField, IDField, NameField

__all__ = [
    "NameField",
    "DateField",
    "IDField",
    "GenderField",
    "ExtractedDocument",
    "parse_name_from_national_id",
    "parse_national_id_date_en",
    "parse_national_id_number",
    "parse_gender_from_national_id",
    "extract_national_id",
]
