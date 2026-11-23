import pytest
from src.ocr.base import OCRResult
from src.extraction.document import extract_national_id
from src.extraction.schemas import ExtractedDocument, NameField, DateField, IDField, GenderField


def test_extract_national_id_standard():
    mock_ocr = {
        "full_name_en": OCRResult(text="Abebe Kebede Tesema", confidence=0.96),
        "date_of_birth_en": OCRResult(text="11/Sep/1991", confidence=0.99),
        "date_of_expiry_en": OCRResult(text="19/Sep/2031", confidence=0.99),
        "id": OCRResult(text="285473403197", confidence=0.99),
        "sex_en": OCRResult(text="Male", confidence=0.98),
    }

    doc: ExtractedDocument = extract_national_id(mock_ocr)

    assert doc.document_type == "national_id"

    # Name
    assert isinstance(doc.name, NameField)
    assert doc.name.first_name == "Abebe"
    assert doc.name.father_name == "Kebede"
    assert doc.name.grandfather_name == "Tesema"
    assert doc.name.full_name == "Abebe Kebede Tesema"
    assert doc.name.confidence == 0.96

    # Date of Birth
    assert isinstance(doc.date_of_birth, DateField)
    assert doc.date_of_birth.gregorian_date == "1991-09-11"
    assert doc.date_of_birth.is_expired is None

    # Date of Expiry (in future)
    assert isinstance(doc.date_of_expiry, DateField)
    assert doc.date_of_expiry.gregorian_date == "2031-09-19"
    assert doc.date_of_expiry.is_expired is False

    # ID Number
    assert isinstance(doc.id_number, IDField)
    assert doc.id_number.id_number == "285473403197"
    assert doc.id_number.is_valid_format is True

    # Sex / Gender
    assert isinstance(doc.sex, GenderField)
    assert doc.sex.gender == "male"
    assert doc.sex.confidence == 0.98

    # Raw fields preserved
    assert doc.raw_fields == mock_ocr
