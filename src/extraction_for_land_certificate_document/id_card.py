"""Read a Kebele ID card with the line-based pipeline (no template)."""

import re
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from rapidfuzz import fuzz, process

from src.extraction.schemas import DateField, ExtractedDocument, GenderField, IDField
from src.extraction_for_land_certificate_document.document import (
    find_fields_recording_rereads,
    save_fields_debug,
    to_name,
)
from src.extraction_for_land_certificate_document.ethiopian_date import (
    parse_ethiopian_date,
)
from src.extraction_for_land_certificate_document.field_finder import FoundField
from src.extraction_for_land_certificate_document.id_card_fields import (
    ID_CARD_FIELDS,
    KEBELE_ID_NUMBER_PATTERN,
    SEX_VALUES,
)
from src.ocr_for_land_certificate_document.reader import Language, OCRLine

SEX_MATCH_THRESHOLD = 75


def _sex(field: FoundField) -> GenderField:
    match = process.extractOne(
        field.value.lower(),
        SEX_VALUES.keys(),
        scorer=fuzz.ratio,
        score_cutoff=SEX_MATCH_THRESHOLD,
    )
    return GenderField(
        gender=SEX_VALUES[match[0]] if match else None, confidence=field.confidence
    )


def _date(field: FoundField) -> DateField:
    """A full Ethiopian date when readable, else the raw text (e.g. a birth year)."""
    parsed = parse_ethiopian_date(field.value, field.confidence)
    return parsed or DateField(raw_text=field.value, confidence=field.confidence)


def _id_number(field: FoundField) -> IDField:
    return IDField(
        id_number=field.value,
        document_type="kebele",
        is_valid_format=re.fullmatch(KEBELE_ID_NUMBER_PATTERN, field.value) is not None,
        confidence=field.confidence,
    )


def extract_id_card(
    lines: list[OCRLine],
    language: Language,
    reread_latin: Callable[[OCRLine], OCRLine] | None = None,
    debug_dir: Path | None = None,
) -> ExtractedDocument:
    """Find name, sex, birth date, ID number, and issue date on a Kebele ID."""
    specs = ID_CARD_FIELDS[language]
    found, rereads = find_fields_recording_rereads(
        lines, specs, reread_latin, record=debug_dir is not None
    )
    name = found.get("full_name")
    sex = found.get("sex")
    birth = found.get("date_of_birth")
    number = found.get("id_number")
    issue = found.get("issue_date")

    document = ExtractedDocument(
        document_type="kebele_id",
        name=to_name(name.value, name.confidence) if name else None,
        sex=_sex(sex) if sex else None,
        date_of_birth=_date(birth) if birth else None,
        id_number=_id_number(number) if number else None,
        date_of_issue=parse_ethiopian_date(issue.value, issue.confidence)
        if issue
        else None,
        raw_fields=found,
    )

    if debug_dir is not None:
        save_fields_debug(
            lines,
            specs,
            found,
            {
                "parsed": {
                    "name": document.name and document.name.full_name,
                    "sex": document.sex and document.sex.gender,
                    "date_of_birth": document.date_of_birth
                    and asdict(document.date_of_birth),
                    "id_number": document.id_number and asdict(document.id_number),
                    "issue_date": document.date_of_issue
                    and asdict(document.date_of_issue),
                }
            },
            rereads,
            debug_dir,
        )
    return document
