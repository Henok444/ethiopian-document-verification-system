import pytest
from src.extraction.gender import parse_gender_from_national_id
from src.extraction.schemas import GenderField


def test_parse_gender_male():
    res: GenderField = parse_gender_from_national_id("Male", confidence=0.98)
    assert res.gender == "male"
    assert res.confidence == 0.98


def test_parse_gender_female():
    res: GenderField = parse_gender_from_national_id("FEMALE", confidence=0.95)
    assert res.gender == "female"
    assert res.confidence == 0.95


def test_parse_gender_with_spaces():
    res: GenderField = parse_gender_from_national_id("  Male  ", confidence=0.9)
    assert res.gender == "male"


def test_parse_gender_invalid_returns_none():
    res: GenderField = parse_gender_from_national_id("Unknown", confidence=0.5)
    assert res.gender is None
    assert res.confidence == 0.5


def test_parse_gender_empty_returns_none():
    res: GenderField = parse_gender_from_national_id("")
    assert res.gender is None
