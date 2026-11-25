from datetime import date

from src.extraction.schemas import DateField, ExtractedDocument, IDField, NameField
from src.extraction_for_land_certificate_document import extract_id_card
from src.ocr_for_land_certificate_document import Language, OCRLine
from src.verification.cross_verifier import verify_borrower_and_land
from src.verification.kebele_id import verify_kebele_id
from src.verification.schemas import VerificationStatus

TODAY = date(2026, 11, 25)


def line(text, bbox, confidence=0.95):
    return OCRLine(text=text, confidence=confidence, bbox=bbox)


# Layout of the Oromia Kebele IDs (kebel_id_3 / kebele_id_4): label and value
# on one row, several fields sharing the second row.
OROMO_ID = [
    line("Maqaa Guutuu:- BAHAMUD WOLIYYEE ABDOO", (30, 140, 760, 170)),
    line(
        "Saala:- Dhiira Umrii:- 26 Guy. Dhal.:- 1996 Lakk.W.Ee:- 1866/2017",
        (30, 175, 790, 205),
    ),
    line("Iddoo Dhal.:- Ganda 01", (30, 215, 520, 245)),
    line("Maqaa Haadha:- Makkoo H Gaatoo", (30, 285, 560, 315)),
    line("Guyyaa Kenname:- 30/05/2017", (30, 400, 520, 430)),
]

AMHARIC_ID = [
    line("ስም ከነአያት ሰጠኝ ዋለ ታደሰ", (50, 40, 380, 70)),
    line("ፆታ ሴት", (50, 200, 300, 230)),
    line("የትውልድ ዘመን 1977", (50, 160, 300, 190)),
    line("መታወቂያው የተሰጠበት ቀን 19/08/2016", (50, 420, 380, 450)),
    line("የመታወቂያ ቁጥር 441/2016", (50, 460, 380, 490)),
]


def test_extract_oromo_kebele_id():
    doc = extract_id_card(OROMO_ID, Language.AFAAN_OROMO)

    assert doc.document_type == "kebele_id"
    assert doc.name.full_name == "BAHAMUD WOLIYYEE ABDOO"
    assert doc.sex.gender == "male"
    assert doc.date_of_birth.raw_text == "1996"
    assert doc.id_number.id_number == "1866/2017"
    assert doc.id_number.is_valid_format
    assert doc.date_of_issue.ethiopian_date == "30/05/2017"
    assert doc.date_of_issue.gregorian_date == "2025-02-07"


def test_mother_name_is_not_taken_as_the_holder_name():
    doc = extract_id_card(OROMO_ID[1:], Language.AFAAN_OROMO)
    assert doc.name is None


def test_extract_amharic_kebele_id():
    doc = extract_id_card(AMHARIC_ID, Language.AMHARIC)

    assert doc.name.full_name == "ሰጠኝ ዋለ ታደሰ"
    assert doc.sex.gender == "female"
    assert doc.date_of_birth.raw_text == "1977"
    assert doc.id_number.id_number == "441/2016"
    assert doc.date_of_issue.ethiopian_date == "19/08/2016"


def kebele_id(issued_ec, issued_gc, number="1866/2017", name_confidence=0.95):
    return ExtractedDocument(
        document_type="kebele_id",
        name=NameField(
            "Caalaa",
            "Bultum",
            "Gammachuu",
            "Caalaa Bultum Gammachuu",
            confidence=name_confidence,
        ),
        id_number=IDField(number, "kebele", "/" in number, 0.95),
        date_of_issue=issued_ec
        and DateField(issued_ec, issued_gc, issued_ec, confidence=0.95),
    )


def statuses(result):
    return {r.rule_name: r.status for r in result.rule_results}


def test_valid_kebele_id_passes():
    result = verify_kebele_id(kebele_id("01/01/2019", "2026-09-11"), today=TODAY)
    assert result.status == VerificationStatus.PASSED
    assert result.document_type == "kebele_id"


def test_kebele_id_expires_one_year_after_issue():
    result = verify_kebele_id(kebele_id("30/05/2017", "2025-02-07"), today=TODAY)
    assert result.status == VerificationStatus.FAILED
    expiry = next(r for r in result.rule_results if r.rule_name == "id_expiry")
    assert "2026-02-07" in expiry.message


def test_longer_validity_can_be_configured():
    result = verify_kebele_id(
        kebele_id("30/05/2017", "2025-02-07"), today=TODAY, validity_years=2
    )
    assert statuses(result)["id_expiry"] == VerificationStatus.PASSED


def test_unreadable_issue_date_and_id_number_need_review():
    result = verify_kebele_id(kebele_id(None, None, number="18E6"), today=TODAY)
    assert result.status == VerificationStatus.NEEDS_REVIEW
    assert statuses(result) == {
        "id_name": VerificationStatus.PASSED,
        "id_number": VerificationStatus.NEEDS_REVIEW,
        "id_expiry": VerificationStatus.NEEDS_REVIEW,
    }


def test_future_issue_date_fails():
    result = verify_kebele_id(kebele_id("01/01/2025", "2032-09-11"), today=TODAY)
    assert statuses(result)["id_expiry"] == VerificationStatus.FAILED


def test_cross_verifier_uses_kebele_rules_for_kebele_ids():
    land = ExtractedDocument(
        "land_certificate",
        name=NameField(
            "Caalaa", "Bultum", "Gammachuu", "Caalaa Bultum Gammachuu", 0.95
        ),
    )
    result = verify_borrower_and_land(
        kebele_id("01/01/2019", "2026-09-11"), land, today=TODAY
    )
    assert result.id_result.document_type == "kebele_id"
    assert result.id_result.status == VerificationStatus.PASSED
    assert result.name_match.status == VerificationStatus.PASSED
