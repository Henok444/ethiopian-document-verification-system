import pytest
from src.extraction.id_number import parse_national_id_number
from src.extraction.schemas import IDField


def test_parse_standard_12_digit_id():
    res: IDField = parse_national_id_number("285473403197", confidence=0.99)
    assert res.id_number == "285473403197"
    assert res.is_valid_format is True
    assert res.confidence == 0.99
    assert res.document_type == "national_id"


def test_parse_space_separated_id():
    res: IDField = parse_national_id_number("2854 7340 3197", confidence=0.95)
    assert res.id_number == "285473403197"
    assert res.is_valid_format is True


def test_parse_hyphen_separated_id():
    res: IDField = parse_national_id_number("2854-7340-3197", confidence=0.92)
    assert res.id_number == "285473403197"
    assert res.is_valid_format is True


def test_parse_prefix_suffix_ocr_noise():
    res: IDField = parse_national_id_number("ID: 285473403197 (FIN)")
    assert res.id_number == "285473403197"
    assert res.is_valid_format is True


def test_parse_mixed_prefix_noise_and_hyphen():
    res: IDField = parse_national_id_number("df123456789-123 qw ", confidence=0.85)
    assert res.id_number == "123456789123"
    assert res.is_valid_format is True
    assert res.confidence == 0.85


def test_parse_invalid_length_returns_invalid():
    res: IDField = parse_national_id_number("12345")
    assert res.id_number is None
    assert res.is_valid_format is False


def test_parse_empty_string_returns_invalid():
    res: IDField = parse_national_id_number("")
    assert res.id_number is None
    assert res.is_valid_format is False


def test_parse_alphabetic_only_returns_invalid():
    res: IDField = parse_national_id_number("NO_DIGITS_HERE")
    assert res.id_number is None
    assert res.is_valid_format is False
