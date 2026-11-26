import numpy as np
import pytest

from src.cv.line_detector import TextLine
from src.ocr.base import OCRResult
from src.ocr.line_reader import read_lines, reread, script_of_text


def text_line(width, height):
    return TextLine(
        bbox=(0, 0, width, height), crop=np.zeros((height, width, 3), np.uint8)
    )


def reader(*texts):
    texts = iter(texts)
    return lambda crop: OCRResult(text=next(texts), confidence=0.9)


def test_every_line_gets_a_status():
    lines = [text_line(200, 30), text_line(5, 5), text_line(200, 30), text_line(22, 20)]
    kept, readings = read_lines(
        lines,
        reader("ወረዳ፡ ፎገራ", "", "በተጨማሪ የሙስሊሙ ማህበረሰብ እያነሳ ያለውን ፍትሃዊ"),
        (reader("ወረዳ ፎገራ"), reader("Woreda: Fogera")),
        reader("ወረዳ ፎገራ"),
    )
    assert [r.status for r in readings] == [
        "kept",
        "dropped_too_small",
        "dropped_empty",
        "dropped_invented_text",
    ]
    assert [line.line_id for line in kept] == [0]
    assert kept[0].alt_texts == ("ወረዳ ፎገራ", "Woreda: Fogera")
    assert kept[0].script == "geez"
    assert readings[0].alt_text == "ወረዳ ፎገራ | Woreda: Fogera"


def test_without_extra_readers_there_are_no_extra_readings():
    kept, _ = read_lines([text_line(200, 30)], reader("Caalaa"))
    assert kept[0].alt_texts == ()
    assert kept[0].script == "unknown"


def test_reread_keeps_position_id_and_script():
    kept, _ = read_lines([text_line(200, 30)], reader("ዐብሃም"), (), reader("ሰ"))
    again = reread(kept[0], reader("0.4149"))
    assert (again.text, again.bbox, again.line_id, again.script) == (
        "0.4149",
        kept[0].bbox,
        0,
        "geez",
    )


@pytest.mark.parametrize(
    ("text", "script"),
    [
        ("ሙከራ ሙከራ ሙከራ", "geez"),
        ("Test Test Test", "latin"),
        ("01/መስከ/1984", "geez"),
        ("11/Sep/1991", "latin"),
        ("285473403197", "digits"),
        ("|-:", "unknown"),
    ],
)
def test_script_of_text(text, script):
    assert script_of_text(text) == script
