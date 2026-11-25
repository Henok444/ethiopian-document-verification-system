from datetime import date

from src.extraction.schemas import DateField, ExtractedDocument, GenderField, IDField, NameField
from src.extraction_for_land_certificate_document.field_finder import FoundField
from src.verification.cross_verifier import verify_borrower_and_land
from src.verification.name_matcher import match_names
from src.verification.schemas import VerificationStatus

TODAY = date(2026, 11, 25)
# Kebele IDs are valid for one year from issue; this one is still valid on TODAY.
RECENT_ISSUE = DateField(raw_text="01/01/2019", gregorian_date="2026-09-11", ethiopian_date="01/01/2019", confidence=0.98)


def land_certificate(name, additional_names=()):
    """A land certificate with every field the land rules check."""
    return ExtractedDocument(
        document_type="land_certificate",
        name=name,
        date_of_issue=DateField(raw_text="9-4-2011", gregorian_date="2018-12-18", ethiopian_date="09/04/2011", confidence=0.95),
        additional_names=list(additional_names),
        raw_fields={"woreda": FoundField("woreda", "Sinana", 0.95, 100.0, 0)},
    )


def borrower(full_name):
    first, father, grandfather = full_name.split()
    return ExtractedDocument(
        document_type="kebele_id",
        name=NameField(first_name=first, father_name=father, grandfather_name=grandfather, full_name=full_name, confidence=0.95),
        date_of_birth=DateField(raw_text="11/Sep/1991", gregorian_date="1991-09-11", confidence=0.98),
        date_of_expiry=DateField(raw_text="19/Sep/2031", gregorian_date="2031-09-19", is_expired=False, confidence=0.99),
        id_number=IDField(id_number="285473403197", is_valid_format=True, confidence=0.99),
        date_of_issue=RECENT_ISSUE,
    )


def name(full_name, confidence=0.96):
    parts = full_name.split()
    return NameField(first_name=parts[0], father_name=parts[1], grandfather_name=parts[2], full_name=full_name, confidence=confidence)


def test_match_names_exact_latin_qubee():
    res = match_names("Caalaa Guddataa Tolasaa", "Caalaa Guddataa Tolasaa")
    assert res.status == VerificationStatus.PASSED
    assert "100.0%" in res.message


def test_match_names_exact_amharic():
    res = match_names("አበበ ከበደ ተሰማ", "አበበ ከበደ ተሰማ")
    assert res.status == VerificationStatus.PASSED
    assert "100.0%" in res.message


def test_match_names_ethiopic_phonetic_variations():
    # ሠይፉ vs ሰይፉ (ሠ and ሰ are phonetically identical in modern Amharic)
    res = match_names("አበበ ሠይፉ ተሰማ", "አበበ ሰይፉ ተሰማ")
    assert res.status == VerificationStatus.PASSED
    assert "100.0%" in res.message


def test_match_names_title_stripping():
    # "አቶ ማህሌት ንጉሴ" vs "ማህሌት ንጉሴ"
    res = match_names("አቶ ማህሌት ንጉሴ በቀለ", "ማህሌት ንጉሴ በቀለ")
    assert res.status == VerificationStatus.PASSED


def test_match_names_slight_ocr_noise():
    # 1 character typo from OCR
    res = match_names("Abebe Kebede Tesema", "Abcbe Kebede Tesema")
    assert res.status == VerificationStatus.PASSED


def test_match_names_complete_mismatch_fails():
    res = match_names("Abebe Kebede Tesema", "Chala Gudata Tolasa")
    assert res.status == VerificationStatus.FAILED
    assert "mismatch" in res.message.lower()


def test_verify_borrower_and_land_matching_application():
    id_doc = ExtractedDocument(
        document_type="kebele_id",
        name=NameField(first_name="Abebe", father_name="Kebede", grandfather_name="Tesema", full_name="Abebe Kebede Tesema", confidence=0.95),
        date_of_birth=DateField(raw_text="11/Sep/1991", gregorian_date="1991-09-11", confidence=0.98),
        date_of_expiry=DateField(raw_text="19/Sep/2031", gregorian_date="2031-09-19", is_expired=False, confidence=0.99),
        id_number=IDField(id_number="285473403197", is_valid_format=True, confidence=0.99),
        sex=GenderField(gender="male", confidence=0.95),
        date_of_issue=RECENT_ISSUE,
    )

    land_doc = land_certificate(
        NameField(first_name="Abebe", father_name="Kebede", grandfather_name="Tesema", full_name="Abebe Kebede Tesema", confidence=0.96),
    )

    result = verify_borrower_and_land(id_doc, land_doc, woreda="sinana", today=TODAY)
    assert result.status == VerificationStatus.PASSED
    assert result.land_result.status == VerificationStatus.PASSED
    assert result.name_match.status == VerificationStatus.PASSED
    assert result.id_result.status == VerificationStatus.PASSED
    assert "PASSED" in result.summary


def test_verify_borrower_and_land_mismatch_fails():
    id_doc = ExtractedDocument(
        document_type="kebele_id",
        name=NameField(first_name="Abebe", father_name="Kebede", grandfather_name="Tesema", full_name="Abebe Kebede Tesema", confidence=0.95),
        date_of_birth=DateField(raw_text="11/Sep/1991", gregorian_date="1991-09-11", confidence=0.98),
        date_of_expiry=DateField(raw_text="19/Sep/2031", gregorian_date="2031-09-19", is_expired=False, confidence=0.99),
        id_number=IDField(id_number="285473403197", is_valid_format=True, confidence=0.99),
    )

    # Different owner on the land certificate!
    land_doc = ExtractedDocument(
        document_type="land_certificate",
        name=NameField(first_name="Caalaa", father_name="Guddataa", grandfather_name="Tolasaa", full_name="Caalaa Guddataa Tolasaa", confidence=0.96),
    )

    result = verify_borrower_and_land(id_doc, land_doc, woreda="sinana")
    assert result.status == VerificationStatus.FAILED
    assert result.name_match.status == VerificationStatus.FAILED


def test_borrower_matching_a_co_holder_passes():
    land_doc = land_certificate(
        name("Naggasaa Lammaa Baadhaadha"),
        additional_names=[name("Asheeti Warquu Abbabaa")],
    )
    result = verify_borrower_and_land(borrower("Asheeti Warquu Abbabaa"), land_doc, today=TODAY)
    assert result.status == VerificationStatus.PASSED
    assert result.name_match.status == VerificationStatus.PASSED


def test_borrower_matching_no_holder_fails():
    land_doc = land_certificate(
        name("Naggasaa Lammaa Baadhaadha"),
        additional_names=[name("Asheeti Warquu Abbabaa")],
    )
    result = verify_borrower_and_land(borrower("Caalaa Guddataa Tolasaa"), land_doc, today=TODAY)
    assert result.status == VerificationStatus.FAILED


def test_land_needing_review_sends_application_to_review():
    land_doc = ExtractedDocument(document_type="land_certificate", name=name("Abebe Kebede Tesema"))
    result = verify_borrower_and_land(borrower("Abebe Kebede Tesema"), land_doc, today=TODAY)
    assert result.name_match.status == VerificationStatus.PASSED
    assert result.land_result.status == VerificationStatus.NEEDS_REVIEW
    assert result.status == VerificationStatus.NEEDS_REVIEW
