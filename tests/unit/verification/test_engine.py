import pytest

from src.extraction.schemas import DateField, ExtractedDocument, GenderField, IDField, NameField
from src.verification.engine import verify_national_id
from src.verification.schemas import VerificationStatus


@pytest.fixture
def valid_document():
    return ExtractedDocument(
        document_type="national_id",
        name=NameField(
            first_name="Abebe",
            father_name="Kebede",
            grandfather_name="Tesema",
            full_name="Abebe Kebede Tesema",
            confidence=0.96,
        ),
        date_of_birth=DateField(
            raw_text="11/Sep/1991",
            gregorian_date="1991-09-11",
            confidence=0.98,
        ),
        date_of_expiry=DateField(
            raw_text="19/Sep/2031",
            gregorian_date="2031-09-19",
            is_expired=False,
            confidence=0.99,
        ),
        id_number=IDField(
            id_number="285473403197",
            is_valid_format=True,
            confidence=0.99,
        ),
        sex=GenderField(gender="male", confidence=0.95),
    )


def test_verify_valid_national_id_passes(valid_document):
    res = verify_national_id(valid_document)
    assert res.status == VerificationStatus.PASSED
    assert len(res.rule_results) == 4
    assert all(r.status == VerificationStatus.PASSED for r in res.rule_results)
    assert "PASSED" in res.summary


def test_verify_expired_id_fails(valid_document):
    valid_document.date_of_expiry.is_expired = True
    res = verify_national_id(valid_document)
    assert res.status == VerificationStatus.FAILED
    failed_rules = [r for r in res.rule_results if r.status == VerificationStatus.FAILED]
    assert len(failed_rules) == 1
    assert failed_rules[0].rule_name == "document_expiry"


def test_verify_low_confidence_needs_review(valid_document):
    valid_document.name.confidence = 0.65  # Below default min_confidence=0.80
    res = verify_national_id(valid_document)
    assert res.status == VerificationStatus.NEEDS_REVIEW
    review_rules = [r for r in res.rule_results if r.status == VerificationStatus.NEEDS_REVIEW]
    assert len(review_rules) == 1
    assert review_rules[0].rule_name == "name_confidence"


def test_verify_missing_name_fails(valid_document):
    valid_document.name = None
    res = verify_national_id(valid_document)
    assert res.status == VerificationStatus.FAILED
    assert any(r.rule_name == "name_completeness" and r.status == VerificationStatus.FAILED for r in res.rule_results)


def test_verify_missing_grandfather_name_fails(valid_document):
    valid_document.name.grandfather_name = None
    res = verify_national_id(valid_document)
    assert res.status == VerificationStatus.FAILED
    assert any(r.rule_name == "name_completeness" and r.status == VerificationStatus.FAILED for r in res.rule_results)


def test_verify_invalid_id_format_fails(valid_document):
    valid_document.id_number.is_valid_format = False
    res = verify_national_id(valid_document)
    assert res.status == VerificationStatus.FAILED
    assert any(r.rule_name == "id_number_validity" and r.status == VerificationStatus.FAILED for r in res.rule_results)


def test_verify_missing_dob_fails(valid_document):
    valid_document.date_of_birth = None
    res = verify_national_id(valid_document)
    assert res.status == VerificationStatus.FAILED
    assert any(r.rule_name == "date_of_birth_validity" and r.status == VerificationStatus.FAILED for r in res.rule_results)
