"""
Verification Engine: Evaluates parsed Ethiopian documents against validation rules.
"""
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
    raise NotImplementedError("To be implemented by Lead AI/ML Engineer")
