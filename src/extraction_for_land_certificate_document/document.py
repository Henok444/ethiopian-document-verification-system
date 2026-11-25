"""Assemble an ExtractedDocument from land certificate OCR lines."""

from collections.abc import Callable

from src.extraction.schemas import ExtractedDocument, NameField
from src.extraction_for_land_certificate_document.ethiopian_date import (
    parse_ethiopian_date,
)
from src.extraction_for_land_certificate_document.field_finder import (
    FoundField,
    find_fields,
)
from src.extraction_for_land_certificate_document.fields import LAND_CERTIFICATE_FIELDS
from src.ocr_for_land_certificate_document.reader import Language, OCRLine


def _to_name(field: FoundField) -> NameField:
    words = field.value.split()
    return NameField(
        first_name=words[0],
        father_name=words[1] if len(words) > 1 else "",
        grandfather_name=words[2] if len(words) > 2 else None,
        full_name=" ".join(words),
        confidence=field.confidence,
    )


def extract_land_certificate(
    lines: list[OCRLine],
    language: Language,
    reread_latin: Callable[[OCRLine], OCRLine] | None = None,
) -> ExtractedDocument:
    """Pass LandCertificateOCR.reread_latin so digit/code values are read in English."""
    found = find_fields(lines, LAND_CERTIFICATE_FIELDS[language], reread_latin)
    name = found.get("landholder_name")
    issue = found.get("issue_date")
    return ExtractedDocument(
        document_type="land_certificate",
        name=_to_name(name) if name else None,
        date_of_issue=parse_ethiopian_date(issue.value, issue.confidence)
        if issue
        else None,
        raw_fields=found,
    )
