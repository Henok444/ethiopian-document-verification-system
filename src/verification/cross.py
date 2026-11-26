"""Cross-document checks between the ID card and the land certificate."""

from collections.abc import Callable
from dataclasses import dataclass, field

from src.extraction.schemas import FieldValue, NameField
from src.verification.name_matcher import match_names
from src.verification.rules import REVIEW, worst
from src.verification.schemas import RuleResult, VerificationStatus

_RANK = {VerificationStatus.PASSED: 0, REVIEW: 1, VerificationStatus.FAILED: 2}


@dataclass(frozen=True)
class CrossCheck:
    key: str
    label: str
    id_fields: tuple[str, ...]
    land_fields: tuple[str, ...]
    run: Callable[[dict[str, FieldValue], dict[str, FieldValue], float], RuleResult]


@dataclass
class CrossResult:
    status: VerificationStatus
    checks: list[RuleResult] = field(default_factory=list)


def _name_match(id_values, land_values, pass_threshold) -> RuleResult:
    """The ID name against every landholder; an unreadable name needs review.

    Names in different scripts (Latin vs Ge'ez) are treated as different people.
    """
    id_name = id_values.get("name")
    holder = land_values.get("landholder_name")
    if id_name is None or not isinstance(id_name.parsed, NameField):
        return RuleResult("name", REVIEW, "The name on the ID could not be read")
    holders = []
    if holder is not None and isinstance(holder.parsed, NameField):
        holders = [holder.parsed, *holder.additional]
    if not holders:
        return RuleResult(
            "name",
            REVIEW,
            "No landholder name could be read on the land certificate",
            id_name.value,
        )
    best = min(
        (
            match_names(id_name.parsed, h, pass_threshold=pass_threshold)
            for h in holders
        ),
        key=lambda r: _RANK[r.status],
    )
    return RuleResult("name", best.status, best.message, best.found_value)


CROSS_CHECKS = {
    "name": CrossCheck(
        "name",
        "Borrower's ID name matches a landholder",
        ("name",),
        ("landholder_name",),
        _name_match,
    ),
}


def cross_verify(
    selected: list[str],
    id_values: dict[str, FieldValue],
    land_values: dict[str, FieldValue],
    name_pass_threshold: float = 0.85,
) -> CrossResult:
    checks = [
        CROSS_CHECKS[key].run(id_values, land_values, name_pass_threshold)
        for key in selected
    ]
    return CrossResult(worst(c.status for c in checks), checks)
