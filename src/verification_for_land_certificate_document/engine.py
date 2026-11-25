"""Verification rules for land certificates."""

from datetime import date

from src.extraction.schemas import ExtractedDocument
from src.verification.schemas import RuleResult, VerificationResult, VerificationStatus

LOCATION_FIELDS = ("kebele", "woreda")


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
    if not name.father_name:
        return RuleResult(
            "landholder_name",
            VerificationStatus.NEEDS_REVIEW,
            "Landholder name has one part; expected at least name and father's name",
            name.full_name,
        )
    return RuleResult(
        "landholder_name",
        VerificationStatus.PASSED,
        "Landholder name found",
        name.full_name,
    )


def _location_rule(document: ExtractedDocument, min_confidence: float) -> RuleResult:
    found = [
        document.raw_fields[f] for f in LOCATION_FIELDS if f in document.raw_fields
    ]
    if not found:
        return RuleResult(
            "land_location",
            VerificationStatus.NEEDS_REVIEW,
            "Neither kebele nor woreda was found on the land certificate",
        )
    best = max(found, key=lambda f: f.confidence)
    value = f"{best.name}: {best.value}"
    if best.confidence < min_confidence:
        return RuleResult(
            "land_location",
            VerificationStatus.NEEDS_REVIEW,
            f"Location confidence {best.confidence:.2f} is below "
            f"minimum {min_confidence:.2f}",
            value,
        )
    return RuleResult(
        "land_location", VerificationStatus.PASSED, "Land location found", value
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
    return VerificationResult(
        status=status,
        rule_results=rules,
        document_type="land_certificate",
        summary=f"Land Certificate verification {status.value.upper()}",
    )
