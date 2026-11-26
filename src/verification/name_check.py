"""The only decision for kebele IDs: does the ID name match a registered landholder?"""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from src.extraction.schemas import ExtractedDocument
from src.verification.name_matcher import match_names
from src.verification.schemas import RuleResult, VerificationStatus

_RANK = {
    VerificationStatus.PASSED: 0,
    VerificationStatus.NEEDS_REVIEW: 1,
    VerificationStatus.FAILED: 2,
}


@dataclass
class NameCheckResult:
    status: VerificationStatus
    name_match: RuleResult
    id_name: str | None
    land_names: list[str] = field(default_factory=list)
    summary: str = ""


def _unreadable(message: str, id_name: str | None, land_names: list[str]):
    rule = RuleResult(
        "cross_document_name_match", VerificationStatus.NEEDS_REVIEW, message
    )
    return NameCheckResult(
        VerificationStatus.NEEDS_REVIEW,
        rule,
        id_name,
        land_names,
        f"Name check NEEDS_REVIEW: {message}",
    )


def verify_name_match(
    id_document: ExtractedDocument,
    land_document: ExtractedDocument,
    pass_threshold: float = 0.85,
    debug_dir: Path | None = None,
) -> NameCheckResult:
    """Best match of the ID name against every landholder on the certificate.

    An unreadable name on either document needs review rather than failing:
    it is not evidence of a different person.
    """
    holders = [n for n in (land_document.name, *land_document.additional_names) if n]
    land_names = [h.full_name for h in holders]
    id_name = id_document.name.full_name if id_document.name else None

    if not id_name:
        result = _unreadable("The name on the ID could not be read", None, land_names)
    elif not holders:
        result = _unreadable(
            "No landholder name could be read on the land certificate",
            id_name,
            land_names,
        )
    else:
        match = min(
            (
                match_names(id_document.name, h, pass_threshold=pass_threshold)
                for h in holders
            ),
            key=lambda r: _RANK[r.status],
        )
        result = NameCheckResult(
            match.status,
            match,
            id_name,
            land_names,
            f"Name check {match.status.value.upper()}: {match.message}",
        )

    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)
        (debug_dir / "result.json").write_text(
            json.dumps(asdict(result), ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return result
