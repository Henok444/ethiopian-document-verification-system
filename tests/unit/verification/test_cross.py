from src.extraction.names import name_from_text
from src.extraction.schemas import FieldValue
from src.verification.cross import cross_verify
from src.verification.schemas import VerificationStatus


def name_value(field, text, *also):
    return FieldValue(
        field,
        text,
        0.9,
        text,
        "line 1",
        name_from_text(text, 0.9),
        [name_from_text(a, 0.9) for a in also],
    )


def check(id_name, *holders):
    id_values = {"name": name_value("name", id_name)} if id_name else {}
    land_values = (
        {"landholder_name": name_value("landholder_name", *holders)} if holders else {}
    )
    return cross_verify(["name"], id_values, land_values)


def test_matching_name_passes():
    result = check("Caalaa Bultum Gammachuu", "Caalaa Bultum Gammachuu")
    assert result.status == VerificationStatus.PASSED
    assert result.checks[0].rule_name == "name"


def test_matching_a_co_holder_passes():
    result = check(
        "Asheeti Warquu Abbabaa", "Naggasaa Lammaa Baadhaadha", "Asheeti Warquu Abbabaa"
    )
    assert result.status == VerificationStatus.PASSED


def test_different_person_fails():
    assert check("Abebe Kebede Tesema", "Caalaa Guddataa Tolasaa").status == (
        VerificationStatus.FAILED
    )


def test_names_in_different_scripts_fail():
    assert (
        check("Abebe Kebede Tesema", "አበበ ከበደ ተሰማ").status == VerificationStatus.FAILED
    )


def test_unreadable_names_need_review():
    assert (
        check(None, "Caalaa Bultum Gammachuu").status == VerificationStatus.NEEDS_REVIEW
    )
    assert check("Caalaa Bultum Gammachuu").status == VerificationStatus.NEEDS_REVIEW


def test_no_checks_selected_passes_trivially():
    assert cross_verify([], {}, {}).status == VerificationStatus.PASSED
