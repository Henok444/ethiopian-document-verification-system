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
    found = find_fields([line("የባለ ይዞታዉ ስም፡ ሰጠኝ ዋለ", (0, 0, 300, 30))], (NAME,))
    assert found["name"].value == "ሰጠኝ ዋለ"
    assert 80 <= found["name"].label_score < 100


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
