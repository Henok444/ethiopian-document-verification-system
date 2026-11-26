"""
Verification Rules Engine: Evaluates ExtractedDocument against business & KYC rules.
"""
from .cross_verifier import CrossDocumentVerificationResult, verify_borrower_and_land
from .engine import verify_national_id
from .kebele_id import verify_kebele_id
from .name_check import NameCheckResult, verify_name_match
from .name_matcher import match_names
from .schemas import RuleResult, VerificationResult, VerificationStatus

__all__ = [
    "VerificationStatus",
    "RuleResult",
    "VerificationResult",
    "CrossDocumentVerificationResult",
    "verify_national_id",
    "verify_kebele_id",
    "NameCheckResult",
    "verify_name_match",
    "verify_borrower_and_land",
    "match_names",
]
