import numpy as np

from src.cv.line_detector import TextLine
from src.ocr.base import OCRResult
from src.ocr.line_reader import read_lines, reread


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
        reader("ወረዳ ፎገራ"),
    )
    assert [r.status for r in readings] == [
        "kept",
        "dropped_too_small",
        "dropped_empty",
        "dropped_invented_text",
    ]
    assert [line.line_id for line in kept] == [0]
    assert kept[0].alt_text == "ወረዳ ፎገራ"


def test_without_label_reader_there_is_no_second_reading():
    kept, _ = read_lines([text_line(200, 30)], reader("Caalaa"))
    assert kept[0].alt_text == ""


def test_reread_keeps_position_and_id():
    kept, _ = read_lines([text_line(200, 30)], reader("ዐብሃም"))
    again = reread(kept[0], reader("0.4149"))
    assert (again.text, again.bbox, again.line_id) == ("0.4149", kept[0].bbox, 0)
