"""
Cross-Document Verifier: Orchestrates joint verification between Kebele/National ID and Landholding Certificate.
"""
from dataclasses import dataclass
from datetime import date
from typing import Optional

from src.extraction.schemas import ExtractedDocument
from src.verification.engine import verify_national_id
from src.verification.kebele_id import verify_kebele_id
from src.verification.name_matcher import match_names
from src.verification.schemas import RuleResult, VerificationResult, VerificationStatus

_STATUS_RANK = {
    VerificationStatus.PASSED: 0,
    VerificationStatus.NEEDS_REVIEW: 1,
    VerificationStatus.FAILED: 2,
}


@dataclass
class CrossDocumentVerificationResult:
    """Joint verification output for a farmer loan collateral application."""
    status: VerificationStatus
    name_match: RuleResult
    id_result: VerificationResult
    land_result: Optional[VerificationResult] = None
    summary: str = ""
    woreda: Optional[str] = None


def _match_any_holder(
    id_document: ExtractedDocument,
    land_document: ExtractedDocument,
    pass_threshold: float,
) -> RuleResult:
    """Match the borrower against every landholder and keep the best result."""
    id_name = id_document.name if id_document.name else ""
    holders = [land_document.name, *land_document.additional_names]
    results = [
        match_names(id_name=id_name, land_name=h or "", pass_threshold=pass_threshold)
        for h in holders
    ]
    return min(results, key=lambda r: _STATUS_RANK[r.status])


def verify_borrower_and_land(
    id_document: ExtractedDocument,
    land_document: ExtractedDocument,
    woreda: Optional[str] = None,
    min_confidence: float = 0.80,
    name_pass_threshold: float = 0.85,
    today: Optional[date] = None,
) -> CrossDocumentVerificationResult:
    """
    Jointly verifies a borrower's ID card and Landholding Certificate.

    Checks:
      1. ID Document validity (expiry, format, confidence)
      2. Land Certificate rules (landholder name, woreda, issue date)
      3. Cross-document Name Match (borrower vs any registered landholder)
    """
    # Imported here: the land rules import src.verification.schemas, whose package
    # __init__ imports this module, so a top-level import is circular.
    from src.verification_for_land_certificate_document import verify_land_certificate

    if id_document.document_type == "kebele_id":
        id_result = verify_kebele_id(
            id_document, min_confidence=min_confidence, today=today
        )
    else:
        id_result = verify_national_id(id_document, min_confidence=min_confidence)
    land_result = verify_land_certificate(
        land_document, min_confidence=min_confidence, today=today
    )
    name_match_result = _match_any_holder(
        id_document, land_document, name_pass_threshold
    )

    overall_status = max(
        (name_match_result.status, id_result.status, land_result.status),
        key=lambda s: _STATUS_RANK[s],
    )

    summary = (
        f"Loan Collateral Verification {overall_status.value.upper()}: "
        f"{name_match_result.message}. "
        f"ID Status: {id_result.status.value.upper()}. "
        f"Land Status: {land_result.status.value.upper()}."
    )

    return CrossDocumentVerificationResult(
        status=overall_status,
        name_match=name_match_result,
        id_result=id_result,
        land_result=land_result,
        summary=summary,
        woreda=woreda,
    )
