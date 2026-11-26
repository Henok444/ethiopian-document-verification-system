"""Extract the requested fields, either from detected lines or from template crops."""

from collections.abc import Callable

import numpy as np

from src.cv.templates import Document, Template, crop_box
from src.extraction.dates import add_years, parse_date
from src.extraction.field_finder import find_fields, following_rows
from src.extraction.labels import label_specs
from src.extraction.names import name_from_text
from src.extraction.parsers import (
    AREA_PATTERN,
    PARCEL_ID_PATTERN,
    first_match,
    parse_id_number,
    parse_sex,
    place_name,
)
from src.extraction.schemas import DateField, FieldValue
from src.ocr.engines import Language, Recognizer, is_geez
from src.ocr.line_reader import OCRLine

FIELDS = {
    Document.ID_CARD: (
        "name",
        "id_number",
        "date_of_birth",
        "issue_date",
        "expiry_date",
        "sex",
    ),
    Document.LAND_CERTIFICATE: (
        "landholder_name",
        "region",
        "woreda",
        "parcel_id",
        "area",
        "issue_date",
    ),
}

FIELD_LABELS = {
    "name": "Name",
    "landholder_name": "Landholder name(s)",
    "id_number": "ID number",
    "date_of_birth": "Date of birth",
    "issue_date": "Issue date",
    "expiry_date": "Expiry date",
    "sex": "Sex",
    "region": "Region",
    "woreda": "Woreda",
    "parcel_id": "Parcel ID",
    "area": "Area (hectares)",
}

_KIND = {
    "name": "name",
    "landholder_name": "name",
    "sex": "sex",
    "date_of_birth": "date",
    "issue_date": "date",
    "expiry_date": "date",
    "id_number": "id_number",
    "region": "place",
    "woreda": "place",
    "parcel_id": "parcel",
    "area": "area",
}
MAX_ADDITIONAL_HOLDERS = 4


def parse_field(
    field: str, text: str, confidence: float, language: Language, source: str
) -> FieldValue:
    """Parse one field's OCR text; value is None when nothing usable was read."""
    missing = FieldValue(field, None, confidence, text, source)
    match _KIND[field]:
        case "name":
            name = name_from_text(text, confidence)
            return (
                missing
                if name is None
                else FieldValue(field, name.full_name, confidence, text, source, name)
            )
        case "sex":
            sex = parse_sex(text, confidence)
            return (
                missing
                if sex.gender is None
                else FieldValue(field, sex.gender, confidence, text, source, sex)
            )
        case "date":
            parsed = parse_date(text, language != Language.ENGLISH, confidence)
            if parsed is None:
                year = first_match(r"\b(1[89]|20)\d{2}\b", text)
                return (
                    missing
                    if year is None
                    else FieldValue(field, year, confidence, text, source)
                )
            return FieldValue(
                field, _date_text(parsed), confidence, text, source, parsed
            )
        case "id_number":
            number = parse_id_number(text, confidence)
            return (
                missing
                if number is None
                else FieldValue(
                    field, number.id_number, confidence, text, source, number
                )
            )
        case "place":
            place = place_name(text)
            return (
                missing
                if place is None
                else FieldValue(field, place, confidence, text, source)
            )
        case "parcel" | "area":
            pattern = PARCEL_ID_PATTERN if field == "parcel_id" else AREA_PATTERN
            value = first_match(pattern, text)
            return (
                missing
                if value is None
                else FieldValue(field, value, confidence, text, source)
            )


def _date_text(date: DateField) -> str:
    if date.ethiopian_date:
        return f"{date.ethiopian_date} EC ({date.gregorian_date})"
    return date.gregorian_date or date.raw_text


def extract_from_lines(
    lines: list[OCRLine],
    document: Document,
    language: Language,
    fields: list[str],
    reread_latin: Callable[[OCRLine], OCRLine] | None = None,
) -> dict[str, FieldValue]:
    """Find each field's printed label and read the value next to or below it."""
    all_specs = label_specs(document, language)
    specs = tuple(s for s in all_specs if s.name in fields)
    found = find_fields(
        lines, specs, reread_latin, "geez" if is_geez(language) else "latin"
    )

    values = {}
    for field in fields:
        hit = found.get(field)
        if hit is None:
            has_label = any(s.name == field for s in specs)
            reason = "label not found" if has_label else "no label known for this field"
            values[field] = FieldValue(field, None, source=reason)
            continue
        source = f"line {lines[hit.line_index].line_id}"
        values[field] = parse_field(field, hit.value, hit.confidence, language, source)

    holder = found.get("landholder_name")
    if holder is not None and values["landholder_name"].found:
        other_labels = tuple(
            label
            for s in all_specs
            if s.name != "landholder_name"
            for label in s.labels
        )
        rows = following_rows(lines, holder, other_labels, MAX_ADDITIONAL_HOLDERS)
        values["landholder_name"].additional = [
            name
            for text, confidence in rows
            if (name := name_from_text(text, confidence)) is not None
        ]
    return values


def extract_from_template(
    rectified: np.ndarray,
    template: Template,
    fields: list[str],
    recognize: Recognizer,
    language: Language,
) -> tuple[dict[str, FieldValue], list[tuple[str, np.ndarray]]]:
    """Read each field's box on the rectified page; also returns the crops."""
    values, crops = {}, []
    for field in fields:
        box = template.fields.get(field)
        if box is None:
            values[field] = FieldValue(field, None, source="no box in this template")
            continue
        crop = crop_box(rectified, box)
        crops.append((field, crop))
        ocr = recognize(crop)
        values[field] = parse_field(
            field, ocr.text.strip(), ocr.confidence, language, "template box"
        )
    return values, crops


def derive_expiry(values: dict[str, FieldValue], validity_years: int) -> None:
    """Kebele IDs print only the issue date; they are valid for a fixed period."""
    expiry, issue = values.get("expiry_date"), values.get("issue_date")
    if expiry is None or expiry.found or issue is None:
        return
    issued = issue.parsed
    if not isinstance(issued, DateField) or not issued.ethiopian_date:
        return
    day, month, year = issued.ethiopian_date.split("/")
    gregorian = add_years(issued.ethiopian_date, validity_years)
    derived = DateField(
        raw_text=issue.raw_text,
        gregorian_date=gregorian.isoformat(),
        ethiopian_date=f"{day}/{month}/{int(year) + validity_years:04d}",
        confidence=issue.confidence,
    )
    values["expiry_date"] = FieldValue(
        "expiry_date",
        _date_text(derived),
        issue.confidence,
        issue.raw_text,
        f"derived: issue date + {validity_years} year(s)",
        derived,
    )
