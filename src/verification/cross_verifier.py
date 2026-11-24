"""
Cross-Document Verifier: Orchestrates joint verification between Kebele/National ID and Landholding Certificate.
"""
from dataclasses import dataclass, field
from typing import List, Optional

from src.extraction.schemas import ExtractedDocument
from src.verification.engine import verify_national_id
from src.verification.name_matcher import match_names
from src.verification.schemas import RuleResult, VerificationResult, VerificationStatus


@dataclass
class CrossDocumentVerificationResult:
    """Joint verification output for a farmer loan collateral application."""
    status: VerificationStatus
    name_match: RuleResult
    id_result: VerificationResult
    land_result: Optional[VerificationResult] = None
    summary: str = ""
    woreda: Optional[str] = None


def verify_borrower_and_land(
    id_document: ExtractedDocument,
    land_document: ExtractedDocument,
    woreda: Optional[str] = None,
    min_confidence: float = 0.80,
    name_pass_threshold: float = 0.85,
) -> CrossDocumentVerificationResult:
    """
    Jointly verifies a borrower's ID card and Landholding Certificate.

    Checks:
      1. ID Document validity (expiry, format, confidence)
      2. Land Document existence & landholder name presence
      3. Cross-document Name Match (borrower vs landholder)
    """
    # 1. Single document ID check
    id_result = verify_national_id(id_document, min_confidence=min_confidence)

    # 2. Land document check (ensure landholder name exists)
    land_rules: List[RuleResult] = []
    if not land_document.name or not land_document.name.full_name:
        land_rules.append(
            RuleResult(
                rule_name="landholder_name_present",
                status=VerificationStatus.FAILED,
                message="Registered landholder name is missing from Land Certificate",
                found_value=None,
            )
        )
    else:
        land_rules.append(
            RuleResult(
                rule_name="landholder_name_present",
                status=VerificationStatus.PASSED,
                message="Registered landholder name found on Land Certificate",
                found_value=land_document.name.full_name,
            )
        )

    land_status = (
        VerificationStatus.FAILED
        if any(r.status == VerificationStatus.FAILED for r in land_rules)
        else VerificationStatus.PASSED
    )
    land_result = VerificationResult(
        status=land_status,
        rule_results=land_rules,
        document_type="land_certificate",
        summary=f"Land Certificate verification {land_status.value.upper()}",
    )

    # 3. Cross-document name match
    name_match_result = match_names(
        id_name=id_document.name if id_document.name else "",
        land_name=land_document.name if land_document.name else "",
        pass_threshold=name_pass_threshold,
    )

    # 4. Joint Status Decision
    # If name fails or ID fails -> overall FAILED
    if name_match_result.status == VerificationStatus.FAILED or id_result.status == VerificationStatus.FAILED or land_status == VerificationStatus.FAILED:
        overall_status = VerificationStatus.FAILED
    elif name_match_result.status == VerificationStatus.NEEDS_REVIEW or id_result.status == VerificationStatus.NEEDS_REVIEW:
        overall_status = VerificationStatus.NEEDS_REVIEW
    else:
        overall_status = VerificationStatus.PASSED

    summary = (
        f"Loan Collateral Verification {overall_status.value.upper()}: "
        f"{name_match_result.message}. "
        f"ID Status: {id_result.status.value.upper()}."
    )

    return CrossDocumentVerificationResult(
        status=overall_status,
        name_match=name_match_result,
        id_result=id_result,
        land_result=land_result,
        summary=summary,
        woreda=woreda,
    )
