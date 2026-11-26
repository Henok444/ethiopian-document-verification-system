"""Verification: per-document rules, cross-document checks, and name matching."""

from .cross import CROSS_CHECKS, CrossResult, cross_verify
from .name_matcher import match_names
from .rules import RULES, verify
from .schemas import RuleResult, VerificationResult, VerificationStatus

__all__ = [
    "CROSS_CHECKS",
    "RULES",
    "CrossResult",
    "RuleResult",
    "VerificationResult",
    "VerificationStatus",
    "cross_verify",
    "match_names",
    "verify",
]
