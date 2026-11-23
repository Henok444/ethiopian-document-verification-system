import pytest

from src.extraction.name import parse_name_from_national_id
from src.extraction.schemas import NameField


def test_parse_standard_3_part_name():
    res: NameField = parse_name_from_national_id("ejig ayew damte", confidence=0.95)
    assert res.first_name == "ejig"
    assert res.father_name == "ayew"
    assert res.grandfather_name == "damte"
    assert res.full_name == "ejig ayew damte"
    assert res.confidence == 0.95


def test_parse_amharic_3_part_name():
    res: NameField = parse_name_from_national_id("አበበ ከበደ ተሰማ", confidence=0.91)
    assert res.first_name == "አበበ"
    assert res.father_name == "ከበደ"
    assert res.grandfather_name == "ተሰማ"
    assert res.confidence == 0.91


def test_parse_removes_ocr_noise():
    res: NameField = parse_name_from_national_id("07 ABEBE KEBEDE TESEMA /", confidence=0.88)
    assert res.first_name == "ABEBE"
    assert res.father_name == "KEBEDE"
    assert res.grandfather_name == "TESEMA"
    assert res.confidence == 0.88


def test_parse_empty_string_raises():
    with pytest.raises(ValueError):
        parse_name_from_national_id("")
