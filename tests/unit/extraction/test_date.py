import pytest
from src.extraction.date import parse_national_id_date_en
from src.extraction.schemas import DateField


def test_parse_standard_date_of_birth():
    res: DateField = parse_national_id_date_en("11/Sep/1991", confidence=0.99, check_expiry=False)
    assert res.raw_text == "11/Sep/1991"
    assert res.gregorian_date == "1991-09-11"
    assert res.is_expired is None
    assert res.confidence == 0.99


def test_parse_expiry_future():
    res: DateField = parse_national_id_date_en("19/Sep/2035", check_expiry=True)
    assert res.gregorian_date == "2035-09-19"
    assert res.is_expired is False


def test_parse_expiry_past():
    res: DateField = parse_national_id_date_en("11/Sep/1991", check_expiry=True)
    assert res.gregorian_date == "1991-09-11"
    assert res.is_expired is True


def test_parse_fuzzy_ocr_month_typo():
    res: DateField = parse_national_id_date_en("23/sepd/2003")
    assert res.gregorian_date == "2003-09-23"


def test_parse_handles_extra_spaces_and_trailing_slash():
    res: DateField = parse_national_id_date_en("  11 / Sep / 1991 / ")
    assert res.gregorian_date == "1991-09-11"


def test_parse_empty_string_raises():
    with pytest.raises(ValueError):
        parse_national_id_date_en("")


def test_parse_invalid_month_raises():
    with pytest.raises(ValueError):
        parse_national_id_date_en("11/Xyz/1991")


def test_parse_invalid_calendar_day_raises():
    with pytest.raises(ValueError):
        parse_national_id_date_en("32/Jan/2020")
