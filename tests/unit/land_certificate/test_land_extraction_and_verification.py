from datetime import date

import numpy as np

from src.cv_for_land_certificate_document.line_detector import TextLine
from src.extraction_for_land_certificate_document import extract_land_certificate
from src.ocr.base import BaseOCR, OCRResult
from src.ocr_for_land_certificate_document import LandCertificateOCR, Language, OCRLine
from src.verification.schemas import VerificationStatus
from src.verification_for_land_certificate_document import verify_land_certificate

TODAY = date(2026, 11, 25)


def line(text, bbox, confidence=0.95):
    return OCRLine(text=text, confidence=confidence, bbox=bbox)


AMHARIC_CERTIFICATE = [
    line("የባለ ይዞታው/ዋ/ዎች ስም፡", (700, 280, 910, 320)),
    line("ሰጠኝ ዋለ ታደሰ", (730, 320, 800, 350)),
    line("ክልል፡ አማራ", (725, 440, 810, 465)),
    line("ዞን፡ ደቡብ ጎንደር", (930, 425, 1055, 450)),
    line("ወረዳ፡ ፎገራ", (725, 460, 800, 485)),
    line("ቀበሌ፡ አቢካስት", (930, 450, 1040, 475)),
    line("የማሳ መለያ ቁጥር፡", (720, 490, 835, 515)),
    line("AM/CC/49/29/1308/4", (930, 485, 1085, 512)),
    line("የማሳ ስፋት (ሄ/ር)፡", (720, 512, 860, 535)),
    line("0.4149", (935, 510, 985, 530)),
    line("የተሰጠበት ቀን፡ 9-4-2011", (705, 635, 1100, 660)),
]

OROMO_CERTIFICATE = [
    line("Maqaa Abbaa Qabiyyee: Caalaa Bultum Gammachuu", (0, 0, 600, 30)),
    line("Naannoo: Oromiyaa", (0, 40, 300, 70)),
    line("Godina: Arsii Lixaa", (0, 80, 300, 110)),
    line("Aanaa: Shaashamannee", (0, 120, 300, 150)),
    line("Ganda: Kuyyera", (0, 160, 300, 190)),
    line("Bal'ina Lafaa (hek): 0.75", (0, 200, 300, 230)),
    line("Guyyaa Kenname: 12/03/2015", (0, 240, 400, 270)),
]


def test_extract_amharic_certificate():
    doc = extract_land_certificate(AMHARIC_CERTIFICATE, Language.AMHARIC)

    assert doc.document_type == "land_certificate"
    assert doc.name.full_name == "ሰጠኝ ዋለ ታደሰ"
    assert doc.name.first_name == "ሰጠኝ"
    assert doc.name.father_name == "ዋለ"
    assert doc.name.grandfather_name == "ታደሰ"
    assert doc.raw_fields["region"].value == "አማራ"
    assert doc.raw_fields["woreda"].value == "ፎገራ"
    assert "zone" not in doc.raw_fields
    assert "kebele" not in doc.raw_fields
    assert doc.raw_fields["parcel_id"].value == "AM/CC/49/29/1308/4"
    assert doc.raw_fields["area"].value == "0.4149"
    assert doc.date_of_issue.ethiopian_date == "09/04/2011"
    assert doc.date_of_issue.gregorian_date == "2018-12-18"


def test_extract_afaan_oromo_certificate():
    doc = extract_land_certificate(OROMO_CERTIFICATE, Language.AFAAN_OROMO)

    assert doc.name.full_name == "Caalaa Bultum Gammachuu"
    assert doc.raw_fields["region"].value == "Oromiyaa"
    assert doc.raw_fields["woreda"].value == "Shaashamannee"
    assert doc.raw_fields["area"].value == "0.75"
    assert doc.date_of_issue.ethiopian_date == "12/03/2015"


OROMO_MAP_CERTIFICATE = [  # line positions and OCR text from the real cer_3.png
    line("Naannoo Oromiyaa", (99, 120, 220, 145)),
    line("Aanaa Lumee", (99, 160, 220, 185)),
    line("Maqaa Abbaa Qabiyyec/ootaa", (99, 193, 253, 222)),
    line("NAGGASAAL", (117, 212, 185, 238)),
    line("LAMMAA SAADHAAOHA", (173, 216, 294, 243)),
    line("ASHEETI WARQUU ABBABAA", (115, 235, 261, 263)),
    line("Baliina/hek 0.71", (84, 305, 202, 332)),
]


def test_extract_oromo_map_certificate():
    doc = extract_land_certificate(OROMO_MAP_CERTIFICATE, Language.AFAAN_OROMO)

    assert doc.name.full_name == "NAGGASAAL LAMMAA SAADHAAOHA"
    assert [h.full_name for h in doc.additional_names] == ["ASHEETI WARQUU ABBABAA"]
    assert doc.raw_fields["region"].value == "Oromiyaa"
    assert doc.raw_fields["woreda"].value == "Lumee"
    assert doc.raw_fields["area"].value == "0.71"


def test_complete_certificate_passes():
    doc = extract_land_certificate(AMHARIC_CERTIFICATE, Language.AMHARIC)
    result = verify_land_certificate(doc, today=TODAY)

    assert result.status == VerificationStatus.PASSED
    assert result.document_type == "land_certificate"
    assert [r.rule_name for r in result.rule_results] == [
        "landholder_name",
        "land_location",
        "issue_date",
    ]


def test_missing_name_fails():
    lines = [
        ln for ln in AMHARIC_CERTIFICATE if "ስም" not in ln.text and "ሰጠኝ" not in ln.text
    ]
    result = verify_land_certificate(
        extract_land_certificate(lines, Language.AMHARIC), today=TODAY
    )
    assert result.status == VerificationStatus.FAILED


def test_future_issue_date_fails():
    lines = AMHARIC_CERTIFICATE[:-1] + [
        line("የተሰጠበት ቀን፡ 9-4-2025", (705, 635, 1100, 660))
    ]
    result = verify_land_certificate(
        extract_land_certificate(lines, Language.AMHARIC), today=TODAY
    )
    assert result.status == VerificationStatus.FAILED


def test_missing_location_and_date_need_review():
    lines = AMHARIC_CERTIFICATE[:2]
    result = verify_land_certificate(
        extract_land_certificate(lines, Language.AMHARIC), today=TODAY
    )
    statuses = {r.rule_name: r.status for r in result.rule_results}
    assert result.status == VerificationStatus.NEEDS_REVIEW
    assert statuses["land_location"] == VerificationStatus.NEEDS_REVIEW
    assert statuses["issue_date"] == VerificationStatus.NEEDS_REVIEW


def test_low_confidence_name_needs_review():
    lines = [
        line(ln.text, ln.bbox, confidence=0.5) if "ሰጠኝ" in ln.text else ln
        for ln in AMHARIC_CERTIFICATE
    ]
    result = verify_land_certificate(
        extract_land_certificate(lines, Language.AMHARIC), today=TODAY
    )
    name_rule = next(r for r in result.rule_results if r.rule_name == "landholder_name")
    assert name_rule.status == VerificationStatus.NEEDS_REVIEW


class FakeEngine(BaseOCR):
    def __init__(self, text):
        self.text = text
        self.langs = []

    def recognize(self, image, lang="eng", psm=7):
        self.langs.append(lang)
        return OCRResult(text=self.text, confidence=0.9)


def text_line(width, height):
    return TextLine(
        bbox=(0, 0, width, height), crop=np.zeros((height, width, 3), np.uint8)
    )


def reader(text, label_text="ቀበሌ"):
    return LandCertificateOCR(FakeEngine(text), label_engine=FakeEngine(label_text))


def test_reader_routes_language_to_engine():
    engine = FakeEngine("ሰጠኝ ዋለ")
    labels = FakeEngine("ስም")
    LandCertificateOCR(engine, labels).read([text_line(200, 30)], Language.AMHARIC)
    LandCertificateOCR(engine, labels).read([text_line(200, 30)], Language.AFAAN_OROMO)
    assert engine.langs == ["amh", "eng"]


def test_reader_adds_second_reading_for_amharic_only():
    amharic = reader("ሰጠኝ ዋለ", "ሰጠኝ ዋለ!").read([text_line(200, 30)], Language.AMHARIC)
    oromo = reader("Caalaa", "x").read([text_line(200, 30)], Language.AFAAN_OROMO)
    assert amharic[0].alt_text == "ሰጠኝ ዋለ!"
    assert oromo[0].alt_text == ""


def test_reader_drops_invented_text_on_small_crops():
    sentence = "በተጨማሪ የሙስሊሙ ማህበረሰብ እያነሳ ያለውን ፍትሃዊ የመብት ጥያቄ"
    result = reader(sentence).read(
        [text_line(22, 20), text_line(600, 30)], Language.AMHARIC
    )
    assert [ln.bbox for ln in result] == [(0, 0, 600, 30)]


def test_reader_drops_empty_and_tiny_lines():
    assert reader("").read([text_line(200, 30)], Language.AMHARIC) == []
    assert reader("ሰጠኝ").read([text_line(5, 5)], Language.AMHARIC) == []
