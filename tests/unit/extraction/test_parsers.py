from datetime import date

import pytest

from src.extraction.dates import parse_english_date
from src.extraction.names import name_from_text
from src.extraction.parsers import parse_id_number, parse_sex, place_name

TODAY = date(2026, 11, 26)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Caalaa Bultum Gammachuu", "Caalaa Bultum Gammachuu"),
        ("ሰጠኝ፡ዋለ፡ታደሰ፡ገብሬ", "ሰጠኝ ዋለ ታደሰ"),
        ("  BAHAMUD  WOLIYYEE 1866/2017 ", "BAHAMUD WOLIYYEE"),
        ("ሰጠኝዋለ", "ሰጠኝዋለ"),
    ],
)
def test_name_from_text(text, expected):
    assert name_from_text(text, 0.8).full_name == expected


@pytest.mark.parametrize("text", ["", "  ", "1866/2017", ":- /"])
def test_name_from_text_without_a_name(text):
    assert name_from_text(text) is None


@pytest.mark.parametrize(
    ("text", "gender"),
    [
        ("Female", "female"),
        ("F", "female"),
        ("ሴት", "female"),
        ("Dhiira", "male"),
        ("Saala:- Dhiir", "male"),
        ("xyz", None),
    ],
)
def test_parse_sex(text, gender):
    assert parse_sex(text).gender == gender


@pytest.mark.parametrize(
    ("text", "number", "id_format"),
    [
        ("2854 7340 3197", "285473403197", "fayda_fin"),
        ("FIN 2854-7340-3197", "285473403197", "fayda_fin"),
        ("Lakk.W.Ee:- 1866 / 2017", "1866/2017", "kebele"),
        ("No. 271", "271", "other"),
    ],
)
def test_parse_id_number(text, number, id_format):
    parsed = parse_id_number(text)
    assert (parsed.id_number, parsed.id_format) == (number, id_format)
    assert parsed.is_valid_format == (id_format != "other")


def test_parse_id_number_without_digits():
    assert parse_id_number("unreadable") is None


@pytest.mark.parametrize(
    ("text", "iso"),
    [
        ("26 JUN 84", "1984-06-26"),
        ("09 AUG 28", "2028-08-09"),
        ("11/Sep/1991", "1991-09-11"),
        ("2030-11-17", "2030-11-17"),
        ("17/11/2030", "2030-11-17"),
        ("26 JUNE 1984", "1984-06-26"),
    ],
)
def test_parse_english_date(text, iso):
    assert parse_english_date(text, today=TODAY).gregorian_date == iso


def test_place_name_keeps_two_words():
    assert place_name(":- Arsii Lixaa Ganda") == "Arsii Lixaa"
    assert place_name("  ") is None
