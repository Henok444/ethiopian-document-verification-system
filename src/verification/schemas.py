"""
Data contracts for document verification rules and evaluation results.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class VerificationStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"


@dataclass
class RuleResult:
    rule_name: str
    status: VerificationStatus
    message: str
    found_value: Optional[str] = None


@dataclass
class VerificationResult:
    status: VerificationStatus
    rule_results: List[RuleResult] = field(default_factory=list)
    document_type: str = "national_id"
    summary: str = ""
