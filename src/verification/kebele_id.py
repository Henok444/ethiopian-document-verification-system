"""Verification rules for Kebele ID cards read with the line-based pipeline."""

import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from src.extraction.schemas import ExtractedDocument
from src.extraction_for_land_certificate_document.ethiopian_date import (
    ethiopian_to_gregorian,
)
from src.verification.schemas import RuleResult, VerificationResult, VerificationStatus

# The Kebele IDs seen state they are valid for one year from the issue date.
DEFAULT_VALIDITY_YEARS = 1


def _name_rule(document: ExtractedDocument, min_confidence: float) -> RuleResult:
    name = document.name
    if not name or not name.full_name:
        return RuleResult(
            "id_name", VerificationStatus.FAILED, "Name is missing from the ID card"
        )
    if name.confidence < min_confidence:
        return RuleResult(
            "id_name",
            VerificationStatus.NEEDS_REVIEW,
            f"Name confidence {name.confidence:.2f} is below "
            f"minimum {min_confidence:.2f}",
            name.full_name,
        )
    return RuleResult(
        "id_name", VerificationStatus.PASSED, "Name found", name.full_name
    )


def _id_number_rule(document: ExtractedDocument) -> RuleResult:
    number = document.id_number
    if not number or not number.id_number:
        return RuleResult(
            "id_number",
            VerificationStatus.NEEDS_REVIEW,
            "ID number is missing or unreadable",
        )
    if not number.is_valid_format:
        return RuleResult(
            "id_number",
            VerificationStatus.NEEDS_REVIEW,
            "ID number does not look like NUMBER/YEAR",
            number.id_number,
        )
    return RuleResult(
        "id_number", VerificationStatus.PASSED, "ID number found", number.id_number
    )


def _expiry_date(ethiopian_date: str, validity_years: int) -> date:
    day, month, year = (int(p) for p in ethiopian_date.split("/"))
    try:
        return ethiopian_to_gregorian(year + validity_years, month, day)
    except ValueError:  # Pagume 6 only exists in leap years
        return ethiopian_to_gregorian(year + validity_years, month, day - 1)


def _expiry_rule(
    document: ExtractedDocument, today: date, validity_years: int
) -> RuleResult:
    issued = document.date_of_issue
    if not issued or not issued.ethiopian_date or not issued.gregorian_date:
        return RuleResult(
            "id_expiry",
            VerificationStatus.NEEDS_REVIEW,
            "Issue date is missing or unreadable, so expiry can't be checked",
        )
    issue_day = date.fromisoformat(issued.gregorian_date)
    expiry = _expiry_date(issued.ethiopian_date, validity_years)
    value = (
        f"issued {issued.ethiopian_date} EC ({issue_day}), "
        f"valid {validity_years} year(s) to {expiry}"
    )
    if issue_day > today:
        return RuleResult(
            "id_expiry", VerificationStatus.FAILED, "Issue date is in the future", value
        )
    if expiry < today:
        return RuleResult(
            "id_expiry", VerificationStatus.FAILED, f"ID expired on {expiry}", value
        )
    return RuleResult("id_expiry", VerificationStatus.PASSED, "ID is valid", value)


def verify_kebele_id(
    document: ExtractedDocument,
    min_confidence: float = 0.80,
    today: date | None = None,
    validity_years: int = DEFAULT_VALIDITY_YEARS,
    debug_dir: Path | None = None,
) -> VerificationResult:
    rules = [
        _name_rule(document, min_confidence),
        _id_number_rule(document),
        _expiry_rule(document, today or date.today(), validity_years),
    ]
    statuses = {r.status for r in rules}
    if VerificationStatus.FAILED in statuses:
        status = VerificationStatus.FAILED
    elif VerificationStatus.NEEDS_REVIEW in statuses:
        status = VerificationStatus.NEEDS_REVIEW
    else:
        status = VerificationStatus.PASSED
    result = VerificationResult(
        status=status,
        rule_results=rules,
        document_type="kebele_id",
        summary=f"Kebele ID verification {status.value.upper()}",
    )
    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)
        (debug_dir / "04_verification.json").write_text(
            json.dumps(asdict(result), ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return result
