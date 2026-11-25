"""Verification rules for land certificates."""

import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from src.extraction.schemas import ExtractedDocument
from src.verification.schemas import RuleResult, VerificationResult, VerificationStatus
from src.verification_for_land_certificate_document import woredas
from src.verification_for_land_certificate_document.woredas import (
    load_woredas,
    match_woreda,
)


def _name_rule(document: ExtractedDocument, min_confidence: float) -> RuleResult:
    name = document.name
    if not name or not name.full_name:
        return RuleResult(
            "landholder_name",
            VerificationStatus.FAILED,
            "Landholder name is missing from the land certificate",
        )
    if name.confidence < min_confidence:
        return RuleResult(
            "landholder_name",
            VerificationStatus.NEEDS_REVIEW,
            f"Landholder name confidence {name.confidence:.2f} is below "
            f"minimum {min_confidence:.2f}",
            name.full_name,
        )
    # A one-word name is accepted: Surya often drops the space between name parts.
    return RuleResult(
        "landholder_name",
        VerificationStatus.PASSED,
        "Landholder name found",
        name.full_name,
    )


def _location_rule(document: ExtractedDocument, min_confidence: float) -> RuleResult:
    woreda = document.raw_fields.get("woreda")
    if woreda is None:
        return RuleResult(
            "land_location",
            VerificationStatus.NEEDS_REVIEW,
            "Woreda was not found on the land certificate",
        )
    value = f"woreda: {woreda.value}"
    if woreda.confidence < min_confidence:
        return RuleResult(
            "land_location",
            VerificationStatus.NEEDS_REVIEW,
            f"Woreda confidence {woreda.confidence:.2f} is below "
            f"minimum {min_confidence:.2f}",
            value,
        )
    known = load_woredas(woredas.WOREDA_LIST)
    if not known:
        return RuleResult(
            "land_location", VerificationStatus.PASSED, "Land location found", value
        )
    match = match_woreda(woreda.value, known)
    if match is None:
        return RuleResult(
            "land_location",
            VerificationStatus.NEEDS_REVIEW,
            f"'{woreda.value}' is not a known woreda",
            value,
        )
    known_woreda, score = match
    return RuleResult(
        "land_location",
        VerificationStatus.PASSED,
        f"Known woreda (match {score:.0f}%)",
        f"woreda: {woreda.value} = {known_woreda.name}, "
        f"{known_woreda.zone}, {known_woreda.region}",
    )


def _issue_date_rule(
    document: ExtractedDocument, min_confidence: float, today: date
) -> RuleResult:
    issued = document.date_of_issue
    if not issued or not issued.gregorian_date:
        return RuleResult(
            "issue_date",
            VerificationStatus.NEEDS_REVIEW,
            "Issue date is missing or unreadable",
        )
    value = f"{issued.ethiopian_date} EC ({issued.gregorian_date})"
    if date.fromisoformat(issued.gregorian_date) > today:
        return RuleResult(
            "issue_date",
            VerificationStatus.FAILED,
            "Issue date is in the future",
            value,
        )
    if issued.confidence < min_confidence:
        return RuleResult(
            "issue_date",
            VerificationStatus.NEEDS_REVIEW,
            f"Issue date confidence {issued.confidence:.2f} is below "
            f"minimum {min_confidence:.2f}",
            value,
        )
    return RuleResult(
        "issue_date", VerificationStatus.PASSED, "Issue date is valid", value
    )


def verify_land_certificate(
    document: ExtractedDocument,
    min_confidence: float = 0.80,
    today: date | None = None,
    debug_dir: Path | None = None,
) -> VerificationResult:
    rules = [
        _name_rule(document, min_confidence),
        _location_rule(document, min_confidence),
        _issue_date_rule(document, min_confidence, today or date.today()),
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
        document_type="land_certificate",
        summary=f"Land Certificate verification {status.value.upper()}",
    )
    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)
        (debug_dir / "04_verification.json").write_text(
            json.dumps(asdict(result), ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return result
