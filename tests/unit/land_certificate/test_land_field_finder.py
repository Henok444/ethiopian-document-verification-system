import pytest

from src.extraction_for_land_certificate_document.field_finder import (
    FieldSpec,
    find_fields,
)
from src.ocr_for_land_certificate_document.reader import OCRLine

NAME = FieldSpec("name", ("የባለ ይዞታው ስም",), max_words=3)
WOREDA = FieldSpec("woreda", ("ወረዳ",), max_words=2)
AREA = FieldSpec("area", ("የማሳ ስፋት",), value_pattern=r"\d+(?:[.,]\d+)?")


def line(text, bbox, confidence=1.0):
    return OCRLine(text=text, confidence=confidence, bbox=bbox)


def test_value_on_same_line_after_label():
    found = find_fields([line("ወረዳ፡ ፎገራ", (0, 0, 200, 30))], (WOREDA,))
    assert found["woreda"].value == "ፎገራ"
    assert found["woreda"].line_index == 0


def test_value_on_line_to_the_right():
    lines = [
        line("የማሳ ስፋት (ሄ/ር)፡", (0, 100, 200, 130)),
        line("0.4149", (300, 102, 380, 128)),
    ]
    found = find_fields(lines, (AREA,))
    assert found["area"].value == "0.4149"
    assert found["area"].line_index == 1


def test_value_on_line_below():
    lines = [
        line("የባለ ይዞታው ስም፡", (0, 0, 300, 30)),
        line("ሰጠኝ ዋለ", (0, 40, 150, 70)),
    ]
    found = find_fields(lines, (NAME,))
    assert found["name"].value == "ሰጠኝ ዋለ"


def test_label_matches_despite_ocr_errors():
    found = find_fields([line("የባለ ይዞታው ሥም፡ ሰጠኝ ዋለ", (0, 0, 300, 30))], (NAME,))
    assert found["name"].value == "ሰጠኝ ዋለ"
    assert 80 <= found["name"].label_score < 100


def test_label_match_ignores_vowel_order():
    region = FieldSpec("region", ("ክልል",), max_words=2)
    found = find_fields([line("ከልል፡ አማራ", (0, 0, 200, 30))], (region,))
    assert found["region"].value == "አማራ"
    assert found["region"].label_score == 100


def test_value_too_far_to_the_right_is_ignored():
    lines = [
        line("ወረዳ፡", (0, 0, 100, 30)),
        line("በመጪው ዓለም", (300, 2, 400, 28)),
    ]
    assert find_fields(lines, (WOREDA,)) == {}


LATIN_AREA = FieldSpec(
    "area", ("የማሳ ስፋት",), value_pattern=r"\d+(?:[.,]\d+)?", latin_value=True
)


def test_latin_value_is_read_from_english_reread():
    lines = [
        line("የማሳ ስፋት (ሄ/ር)፡", (0, 0, 120, 30)),
        line("ዐብሃም", (150, 0, 220, 30), confidence=0.4),
    ]

    def reread(ln):
        return line("0.4149" if ln.text == "ዐብሃም" else "", ln.bbox, confidence=0.9)

    found = find_fields(lines, (LATIN_AREA,), reread_latin=reread)
    assert found["area"].value == "0.4149"
    assert found["area"].confidence == pytest.approx(0.9)


def test_latin_value_falls_back_to_original_text():
    date_spec = FieldSpec(
        "date", ("የተሰጠበት ቀን",), value_pattern=r"\d{1,2} \S+ \d{4}", latin_value=True
    )
    found = find_fields(
        [line("የተሰጠበት ቀን፡ 9 ጥር 2016", (0, 0, 300, 30))],
        (date_spec,),
        reread_latin=lambda ln: line("garbled", ln.bbox),
    )
    assert found["date"].value == "9 ጥር 2016"


def test_latin_value_without_reread_uses_original_text():
    lines = [line("የማሳ ስፋት፡ 0.25", (0, 0, 200, 30))]
    assert find_fields(lines, (LATIN_AREA,))["area"].value == "0.25"


def test_max_words_trims_trailing_text_and_splits_on_ethiopic_wordspace():
    found = find_fields(
        [line("የባለ ይዞታው ስም፡ማህሌት፡ንጉሴ፡ገብሬ፡በቀን 12", (0, 0, 400, 30))], (NAME,)
    )
    assert found["name"].value == "ማህሌት ንጉሴ ገብሬ"


def test_value_pattern_skips_lines_without_a_match():
    lines = [
        line("የማሳ ስፋት", (0, 0, 120, 30)),
        line("ሄክታር", (200, 2, 260, 28)),
        line("0.25", (0, 40, 60, 70)),
    ]
    found = find_fields(lines, (AREA,))
    assert found["area"].value == "0.25"


def test_confidence_combines_ocr_and_label_scores():
    found = find_fields([line("ወረዳ፡ ፎገራ", (0, 0, 200, 30), confidence=0.9)], (WOREDA,))
    assert found["woreda"].confidence == pytest.approx(0.9)


def test_missing_label_is_not_returned():
    assert find_fields([line("ቀበሌ፡ አዲስ", (0, 0, 200, 30))], (WOREDA,)) == {}
