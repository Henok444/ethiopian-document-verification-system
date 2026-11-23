"""
Verification Engine: Evaluates parsed Ethiopian documents against validation rules.
"""
from typing import List

from src.extraction.schemas import ExtractedDocument
from src.verification.schemas import RuleResult, VerificationResult, VerificationStatus


def verify_national_id(
    document: ExtractedDocument,
    min_confidence: float = 0.80,
) -> VerificationResult:
    """
    Evaluates an ExtractedDocument (National ID) against validation rules:
      1. Confidence gate: fields with confidence < min_confidence -> NEEDS_REVIEW
      2. Name rule: must have personal, father, and grandfather name
      3. ID number rule: must be a valid 12-digit format
      4. Expiry rule: must not be expired
      5. Date of birth rule: must exist

    Aggregates rule results:
      - If ANY rule is FAILED -> overall status is FAILED
      - Elif ANY rule is NEEDS_REVIEW -> overall status is NEEDS_REVIEW
      - Else -> overall status is PASSED
    """
    rule_results: List[RuleResult] = []

    # ------------ 1. NAME FIELD ------------
    name_field = document.name
    if not name_field or not name_field.full_name:
        rule_results.append(
            RuleResult(
                rule_name="name_completeness",
                status=VerificationStatus.FAILED,
                message="Name field is missing from document",
                found_value=None,
            )
        )
    elif name_field.confidence < min_confidence:
        rule_results.append(
            RuleResult(
                rule_name="name_confidence",
                status=VerificationStatus.NEEDS_REVIEW,
                message=f"Name confidence {name_field.confidence:.2f} is below minimum {min_confidence:.2f}",
                found_value=name_field.full_name,
            )
        )
    elif not (name_field.first_name and name_field.father_name and name_field.grandfather_name):
        rule_results.append(
            RuleResult(
                rule_name="name_completeness",
                status=VerificationStatus.FAILED,
                message="Ethiopian name must have 3 parts (personal, father, grandfather)",
                found_value=name_field.full_name,
            )
        )
    else:
        rule_results.append(
            RuleResult(
                rule_name="name_completeness",
                status=VerificationStatus.PASSED,
                message="Full 3-part Ethiopian name verified",
                found_value=name_field.full_name,
            )
        )

    # ------------ 2. ID NUMBER FIELD ------------
    id_field = document.id_number
    if not id_field or not id_field.id_number:
        rule_results.append(
            RuleResult(
                rule_name="id_number_validity",
                status=VerificationStatus.FAILED,
                message="ID number is missing from document",
                found_value=None,
            )
        )
    elif id_field.confidence < min_confidence:
        rule_results.append(
            RuleResult(
                rule_name="id_number_confidence",
                status=VerificationStatus.NEEDS_REVIEW,
                message=f"ID number confidence {id_field.confidence:.2f} is below minimum {min_confidence:.2f}",
                found_value=id_field.id_number,
            )
        )
    elif not id_field.is_valid_format:
        rule_results.append(
            RuleResult(
                rule_name="id_number_validity",
                status=VerificationStatus.FAILED,
                message="ID number format is invalid (must be 12 digits for Fayda)",
                found_value=id_field.id_number,
            )
        )
    else:
        rule_results.append(
            RuleResult(
                rule_name="id_number_validity",
                status=VerificationStatus.PASSED,
                message="12-digit National ID number format verified",
                found_value=id_field.id_number,
            )
        )

    # ------------ 3. DATE OF BIRTH FIELD ------------
    dob_field = document.date_of_birth
    if not dob_field or not dob_field.gregorian_date:
        rule_results.append(
            RuleResult(
                rule_name="date_of_birth_validity",
                status=VerificationStatus.FAILED,
                message="Date of birth is missing from document",
                found_value=None,
            )
        )
    elif dob_field.confidence < min_confidence:
        rule_results.append(
            RuleResult(
                rule_name="date_of_birth_confidence",
                status=VerificationStatus.NEEDS_REVIEW,
                message=f"Date of birth confidence {dob_field.confidence:.2f} is below minimum {min_confidence:.2f}",
                found_value=dob_field.gregorian_date,
            )
        )
    else:
        rule_results.append(
            RuleResult(
                rule_name="date_of_birth_validity",
                status=VerificationStatus.PASSED,
                message="Date of birth verified",
                found_value=dob_field.gregorian_date,
            )
        )

    # ------------ 4. DATE OF EXPIRY FIELD ------------
    expiry_field = document.date_of_expiry
    if not expiry_field or not expiry_field.gregorian_date:
        rule_results.append(
            RuleResult(
                rule_name="document_expiry",
                status=VerificationStatus.FAILED,
                message="Expiry date is missing from document",
                found_value=None,
            )
        )
    elif expiry_field.confidence < min_confidence:
        rule_results.append(
            RuleResult(
                rule_name="document_expiry_confidence",
                status=VerificationStatus.NEEDS_REVIEW,
                message=f"Expiry date confidence {expiry_field.confidence:.2f} is below minimum {min_confidence:.2f}",
                found_value=expiry_field.gregorian_date,
            )
        )
    elif expiry_field.is_expired is True:
        rule_results.append(
            RuleResult(
                rule_name="document_expiry",
                status=VerificationStatus.FAILED,
                message=f"Document expired on {expiry_field.gregorian_date}",
                found_value=expiry_field.gregorian_date,
            )
        )
    else:
        rule_results.append(
            RuleResult(
                rule_name="document_expiry",
                status=VerificationStatus.PASSED,
                message=f"Document is valid until {expiry_field.gregorian_date}",
                found_value=expiry_field.gregorian_date,
            )
        )

    # ------------ 5. AGGREGATION & DECISION ------------
    if any(r.status == VerificationStatus.FAILED for r in rule_results):
        overall_status = VerificationStatus.FAILED
    elif any(r.status == VerificationStatus.NEEDS_REVIEW for r in rule_results):
        overall_status = VerificationStatus.NEEDS_REVIEW
    else:
        overall_status = VerificationStatus.PASSED

    passed_count = sum(1 for r in rule_results if r.status == VerificationStatus.PASSED)
    summary = (
        f"Verification {overall_status.value.upper()}: "
        f"{passed_count}/{len(rule_results)} rules passed."
    )

    return VerificationResult(
        status=overall_status,
        rule_results=rule_results,
        document_type="national_id",
        summary=summary,
    )
