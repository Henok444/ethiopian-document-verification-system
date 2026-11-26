from datetime import date

import pytest

from src.cv.templates import Document
from src.extraction.dates import parse_date
from src.extraction.parsers import parse_id_number
from src.extraction.schemas import FieldValue
from src.verification import woredas
from src.verification.rules import RULES, verify
from src.verification.schemas import VerificationStatus

TODAY = date(2026, 11, 26)
P, F, R = (
    VerificationStatus.PASSED,
    VerificationStatus.FAILED,
    VerificationStatus.NEEDS_REVIEW,
)


def value(field, text, parsed=None, confidence=0.95):
    return FieldValue(field, text, confidence, text, "line 1", parsed)


def date_value(field, text, ethiopian=True):
    return value(field, text, parse_date(text, ethiopian, 0.95))


def rule(document, key, values, min_confidence=0.80):
    result = verify(document, values, [key], min_confidence, TODAY)
    return result.rule_results[0]


ID = Document.ID_CARD
LAND = Document.LAND_CERTIFICATE


def test_rules_declare_the_fields_they_need():
    assert RULES[ID]["expiry"].requires == ("expiry_date", "issue_date")
    assert RULES[LAND]["woreda"].requires == ("woreda",)


@pytest.mark.parametrize(
    ("values", "status"),
    [
        ({"name": value("name", "Abebe Kebede")}, P),
        ({"name": value("name", "Abebe", confidence=0.4)}, R),
        ({"name": FieldValue("name", None)}, R),
        ({}, R),
    ],
)
def test_name_rule(values, status):
    assert rule(ID, "name", values).status == status


@pytest.mark.parametrize(
    ("text", "status"),
    [("441/2016", P), ("2854 7340 3197", P), ("18", R)],
)
def test_id_number_rule(text, status):
    values = {"id_number": value("id_number", text, parse_id_number(text))}
    assert rule(ID, "id_number", values).status == status


@pytest.mark.parametrize(
    ("text", "ethiopian", "status"),
    [
        ("09 AUG 28", False, P),  # Fayda, Gregorian: valid until 2028
        ("19 Sep 2025", False, F),
        ("30/05/2019", True, P),  # Ethiopian 2019 = 2027
        ("1996", True, R),  # a year is not a full date
    ],
)
def test_expiry_rule(text, ethiopian, status):
    values = {"expiry_date": date_value("expiry_date", text, ethiopian)}
    assert rule(ID, "expiry", values).status == status


def test_future_date_of_birth_fails():
    values = {"date_of_birth": date_value("date_of_birth", "01 Jan 2030", False)}
    assert rule(ID, "date_of_birth", values).status == F


@pytest.mark.parametrize(
    ("text", "status"), [("09/04/2011", P), ("09/04/2025", F), ("not a date", R)]
)
def test_issue_date_rule(text, status):
    assert (
        rule(LAND, "issue_date", {"issue_date": date_value("issue_date", text)}).status
        == status
    )


def test_woreda_without_list_passes(tmp_path, monkeypatch):
    monkeypatch.setattr(woredas, "WOREDA_LIST", tmp_path / "missing.csv")
    result = rule(LAND, "woreda", {"woreda": value("woreda", "Lumee")})
    assert result.status == P
    assert "no woreda list" in result.message


def test_overall_status_is_the_worst_rule():
    values = {
        "landholder_name": value("landholder_name", "Caalaa Bultum"),
        "issue_date": date_value("issue_date", "09/04/2025"),
    }
    result = verify(LAND, values, ["landholder_name", "issue_date"], today=TODAY)
    assert result.status == F
    assert [r.status for r in result.rule_results] == [P, F]
