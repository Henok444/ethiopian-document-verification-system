"""Assemble an ExtractedDocument from land certificate OCR lines."""

import csv
import json
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from src.extraction.schemas import ExtractedDocument, NameField
from src.extraction_for_land_certificate_document.ethiopian_date import (
    parse_ethiopian_date,
)
from src.extraction_for_land_certificate_document.field_finder import (
    FieldSpec,
    FoundField,
    find_fields,
    following_rows,
)
from src.extraction_for_land_certificate_document.fields import LAND_CERTIFICATE_FIELDS
from src.ocr_for_land_certificate_document.reader import Language, OCRLine

MAX_ADDITIONAL_HOLDERS = 4
_NAME_WORDS = 3


def to_name(text: str, confidence: float) -> NameField:
    words = text.split()[:_NAME_WORDS]
    return NameField(
        first_name=words[0],
        father_name=words[1] if len(words) > 1 else "",
        grandfather_name=words[2] if len(words) > 2 else None,
        full_name=" ".join(words),
        confidence=confidence,
    )


def _additional_holders(lines, name: FoundField, specs) -> list[NameField]:
    other_labels = tuple(
        label for s in specs if s.name != "landholder_name" for label in s.labels
    )
    rows = following_rows(lines, name, other_labels, MAX_ADDITIONAL_HOLDERS)
    return [to_name(text, confidence) for text, confidence in rows]


def find_fields_recording_rereads(
    lines: list[OCRLine],
    specs: tuple[FieldSpec, ...],
    reread_latin: Callable[[OCRLine], OCRLine] | None,
    record: bool,
) -> tuple[dict[str, FoundField], list[OCRLine]]:
    """find_fields, also returning every English re-read when record is set."""
    rereads: list[OCRLine] = []
    reread = reread_latin
    if reread_latin is not None and record:

        def reread(line: OCRLine) -> OCRLine:
            result = reread_latin(line)
            rereads.append(result)
            return result

    return find_fields(lines, specs, reread), rereads


def extract_landholder_names(
    lines: list[OCRLine], language: Language, debug_dir: Path | None = None
) -> ExtractedDocument:
    """Only the landholder name(s): the first under the label plus any listed below.

    Other fields' labels are used only to know where the list of names ends.
    """
    specs = LAND_CERTIFICATE_FIELDS[language]
    name_spec = next(s for s in specs if s.name == "landholder_name")
    found = find_fields(lines, (name_spec,))
    name = found.get("landholder_name")
    holders = _additional_holders(lines, name, specs) if name else []

    if debug_dir is not None:
        save_fields_debug(
            lines,
            (name_spec,),
            found,
            {"additional_landholders": [h.full_name for h in holders]},
            [],
            debug_dir,
        )
    return ExtractedDocument(
        document_type="land_certificate",
        name=to_name(name.value, name.confidence) if name else None,
        additional_names=holders,
        raw_fields=found,
    )


def extract_land_certificate(
    lines: list[OCRLine],
    language: Language,
    reread_latin: Callable[[OCRLine], OCRLine] | None = None,
    debug_dir: Path | None = None,
) -> ExtractedDocument:
    """Pass LandCertificateOCR.reread_latin so digit/code values are read in English."""
    specs = LAND_CERTIFICATE_FIELDS[language]
    found, rereads = find_fields_recording_rereads(
        lines, specs, reread_latin, record=debug_dir is not None
    )
    name = found.get("landholder_name")
    issue = found.get("issue_date")
    date_of_issue = (
        parse_ethiopian_date(issue.value, issue.confidence) if issue else None
    )
    holders = _additional_holders(lines, name, specs) if name else []

    if debug_dir is not None:
        save_fields_debug(
            lines,
            specs,
            found,
            {
                "issue_date_parsed": date_of_issue and asdict(date_of_issue),
                "additional_landholders": [h.full_name for h in holders],
            },
            rereads,
            debug_dir,
        )

    return ExtractedDocument(
        document_type="land_certificate",
        name=to_name(name.value, name.confidence) if name else None,
        date_of_issue=date_of_issue,
        additional_names=holders,
        raw_fields=found,
    )


def _line_info(lines: list[OCRLine], index: int | None) -> dict | None:
    if index is None:
        return None
    line = lines[index]
    return {"line_id": line.line_id, "text": line.text, "alt_text": line.alt_text}


def save_fields_debug(
    lines: list[OCRLine],
    specs: tuple[FieldSpec, ...],
    found: dict[str, FoundField],
    extra: dict,
    rereads: list[OCRLine],
    debug_dir: Path,
) -> None:
    """Write 03_fields.json (every field, found or not, plus extra) and rereads."""
    debug_dir.mkdir(parents=True, exist_ok=True)
    fields = {}
    for spec in specs:
        f = found.get(spec.name)
        fields[spec.name] = f and {
            "value": f.value,
            "confidence": round(f.confidence, 3),
            "label_score": round(f.label_score, 1),
            "label_line": _line_info(lines, f.label_line_index),
            "value_line": _line_info(lines, f.line_index),
        }
    report = {"fields": fields, **extra}
    (debug_dir / "03_fields.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with open(
        debug_dir / "03_latin_rereads.csv", "w", newline="", encoding="utf-8-sig"
    ) as f:
        writer = csv.writer(f)
        writer.writerow(["line_id", "confidence", "english_text"])
        for line in rereads:
            writer.writerow([line.line_id, round(line.confidence, 3), line.text])
