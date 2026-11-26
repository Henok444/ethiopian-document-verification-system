"""
Data contracts for document verification rules and evaluation results.
"""

from dataclasses import dataclass, field
from enum import Enum


class VerificationStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"


@dataclass
class RuleResult:
    rule_name: str
    status: VerificationStatus
    message: str
    found_value: str | None = None


@dataclass
class VerificationResult:
    status: VerificationStatus
    rule_results: list[RuleResult] = field(default_factory=list)
    document_type: str = "national_id"
    summary: str = ""
