from datetime import date

import pytest

from src.extraction_for_land_certificate_document.ethiopian_date import (
    ethiopian_to_gregorian,
    parse_ethiopian_date,
)


@pytest.mark.parametrize(
    ("ethiopian", "gregorian"),
    [
        ((2016, 1, 1), date(2023, 9, 12)),  # new year before a Gregorian leap year
        ((2015, 1, 1), date(2022, 9, 11)),
        ((2011, 4, 29), date(2019, 1, 7)),  # Genna (Ethiopian Christmas)
        ((2016, 6, 23), date(2024, 3, 2)),  # Adwa Victory Day
        ((2011, 13, 6), date(2019, 9, 11)),  # Pagume 6 in a leap year
    ],
)
def test_ethiopian_to_gregorian(ethiopian, gregorian):
    assert ethiopian_to_gregorian(*ethiopian) == gregorian


@pytest.mark.parametrize(
    ("year", "month", "day"),
    [(2016, 14, 1), (2016, 1, 31), (2016, 13, 6), (2016, 1, 0)],
)
def test_ethiopian_to_gregorian_rejects_invalid_dates(year, month, day):
    with pytest.raises(ValueError):
        ethiopian_to_gregorian(year, month, day)


@pytest.mark.parametrize(
    ("text", "ethiopian", "gregorian"),
    [
        ("12/03/2019 ዓ.ም", "12/03/2019", "2026-11-21"),
        ("9-4-2011", "09/04/2011", "2018-12-18"),
        ("ቀን 9 ጥር 2016", "09/05/2016", "2024-01-18"),
        ("9/ጥር/2016", "09/05/2016", "2024-01-18"),
        ("Guyyaa 9 Amajjii 2016", "09/05/2016", "2024-01-18"),
        ("9 የካቲቲ 2016", "09/06/2016", "2024-02-17"),  # OCR error in the month name
    ],
)
def test_parse_ethiopian_date(text, ethiopian, gregorian):
    result = parse_ethiopian_date(text, confidence=0.9)
    assert result is not None
    assert result.ethiopian_date == ethiopian
    assert result.gregorian_date == gregorian
    assert result.confidence == 0.9
    assert result.raw_text == text


@pytest.mark.parametrize("text", ["no date here", "45/03/2019", "12/14/2019", ""])
def test_parse_ethiopian_date_returns_none_without_valid_date(text):
    assert parse_ethiopian_date(text) is None
