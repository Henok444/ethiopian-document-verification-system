"""Per-document verification rules. Each rule names the fields it needs."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from src.cv.templates import Document
from src.extraction.schemas import DateField, FieldValue, IDField
from src.verification import woredas
from src.verification.schemas import RuleResult, VerificationResult, VerificationStatus

PASSED, FAILED, REVIEW = (
    VerificationStatus.PASSED,
    VerificationStatus.FAILED,
    VerificationStatus.NEEDS_REVIEW,
)
_RANK = {PASSED: 0, REVIEW: 1, FAILED: 2}


@dataclass(frozen=True)
class Context:
    min_confidence: float
    today: date


Check = Callable[[dict[str, FieldValue], Context], RuleResult]


@dataclass(frozen=True)
class Rule:
    key: str
    label: str
    requires: tuple[str, ...]
    check: Check


def worst(statuses) -> VerificationStatus:
    return max(statuses, key=lambda s: _RANK[s], default=PASSED)


def _read(rule: str, value: FieldValue | None, what: str, ctx: Context):
    """The common start of every rule: unreadable or low confidence -> review."""
    if value is None or not value.found:
        return RuleResult(rule, REVIEW, f"{what} could not be read")
    if value.confidence < ctx.min_confidence:
        return RuleResult(
            rule,
            REVIEW,
            f"{what} confidence {value.confidence:.2f} is below "
            f"{ctx.min_confidence:.2f}",
            value.value,
        )
    return None


def _present(field: str, rule: str, what: str) -> Check:
    def check(values, ctx):
        value = values.get(field)
        return _read(rule, value, what, ctx) or RuleResult(
            rule, PASSED, f"{what} found", value.value
        )

    return check


def _gregorian(value: FieldValue) -> date | None:
    parsed = value.parsed
    if isinstance(parsed, DateField) and parsed.gregorian_date:
        return date.fromisoformat(parsed.gregorian_date)
    return None


def _id_number(values, ctx):
    value = values.get("id_number")
    if problem := _read("id_number", value, "ID number", ctx):
        return problem
    parsed = value.parsed
    if not isinstance(parsed, IDField) or not parsed.is_valid_format:
        return RuleResult(
            "id_number",
            REVIEW,
            "ID number is not a Fayda FIN (12 digits) or Kebele NUMBER/YEAR",
            value.value,
        )
    return RuleResult(
        "id_number", PASSED, f"ID number found ({parsed.id_format})", value.value
    )


def _expiry(values, ctx):
    value = values.get("expiry_date")
    if problem := _read("expiry", value, "Expiry date", ctx):
        return problem
    expiry = _gregorian(value)
    if expiry is None:
        return RuleResult(
            "expiry", REVIEW, "Expiry date is not a full date", value.value
        )
    if expiry < ctx.today:
        return RuleResult("expiry", FAILED, f"ID expired on {expiry}", value.value)
    return RuleResult("expiry", PASSED, f"ID is valid until {expiry}", value.value)


def _date_of_birth(values, ctx):
    value = values.get("date_of_birth")
    if problem := _read("date_of_birth", value, "Date of birth", ctx):
        return problem
    born = _gregorian(value)
    if born is not None and born > ctx.today:
        return RuleResult(
            "date_of_birth", FAILED, "Date of birth is in the future", value.value
        )
    return RuleResult("date_of_birth", PASSED, "Date of birth found", value.value)


def _woreda(values, ctx):
    value = values.get("woreda")
    if problem := _read("woreda", value, "Woreda", ctx):
        return problem
    known = woredas.load_woredas(woredas.WOREDA_LIST)
    if not known:
        return RuleResult(
            "woreda",
            PASSED,
            "Woreda found (no woreda list to check it against)",
            value.value,
        )
    match = woredas.match_woreda(value.value, known)
    if match is None:
        return RuleResult(
            "woreda", REVIEW, f"'{value.value}' is not a known woreda", value.value
        )
    known_woreda, score = match
    return RuleResult(
        "woreda",
        PASSED,
        f"Known woreda (match {score:.0f}%)",
        f"{value.value} = {known_woreda.name}, "
        f"{known_woreda.zone}, {known_woreda.region}",
    )


def _issue_date(values, ctx):
    value = values.get("issue_date")
    if problem := _read("issue_date", value, "Issue date", ctx):
        return problem
    issued = _gregorian(value)
    if issued is None:
        return RuleResult(
            "issue_date", REVIEW, "Issue date is not a full date", value.value
        )
    if issued > ctx.today:
        return RuleResult(
            "issue_date", FAILED, "Issue date is in the future", value.value
        )
    return RuleResult("issue_date", PASSED, "Issue date is valid", value.value)


RULES = {
    Document.ID_CARD: {
        rule.key: rule
        for rule in (
            Rule(
                "name", "Name is readable", ("name",), _present("name", "name", "Name")
            ),
            Rule(
                "id_number", "ID number has a valid format", ("id_number",), _id_number
            ),
            # issue_date lets the expiry be derived on Kebele IDs that print no expiry.
            Rule("expiry", "ID is not expired", ("expiry_date", "issue_date"), _expiry),
            Rule(
                "date_of_birth",
                "Date of birth is valid",
                ("date_of_birth",),
                _date_of_birth,
            ),
        )
    },
    Document.LAND_CERTIFICATE: {
        rule.key: rule
        for rule in (
            Rule(
                "landholder_name",
                "Landholder name is readable",
                ("landholder_name",),
                _present("landholder_name", "landholder_name", "Landholder name"),
            ),
            Rule("woreda", "Woreda is a known woreda", ("woreda",), _woreda),
            Rule("issue_date", "Issue date is valid", ("issue_date",), _issue_date),
        )
    },
}


def verify(
    document: Document,
    values: dict[str, FieldValue],
    selected: list[str],
    min_confidence: float = 0.80,
    today: date | None = None,
) -> VerificationResult:
    ctx = Context(min_confidence, today or date.today())
    results = [RULES[document][key].check(values, ctx) for key in selected]
    status = worst(r.status for r in results)
    return VerificationResult(
        status=status,
        rule_results=results,
        document_type=document.value,
        summary=f"{len(results)} rule(s): {status.value.upper()}",
    )
