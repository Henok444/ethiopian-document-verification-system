import cv2
import numpy as np

from src.cv.legacy_cropper import legacy_lines


def card_with_text_lines():
    card = np.full((540, 856, 3), 255, np.uint8)
    for i, text in enumerate(["FULL NAME TEST TEST", "DATE OF BIRTH 01/01/1990"]):
        cv2.putText(
            card, text, (60, 120 + 80 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 2
        )
    return card


def test_each_printed_line_becomes_one_crop():
    lines = legacy_lines(card_with_text_lines())
    assert len(lines) == 2
    first, second = (line.bbox for line in lines)
    assert first[1] < second[1]  # top to bottom
    assert all(
        line.crop.shape[:2] == (b[3] - b[1], b[2] - b[0])
        for line, b in zip(lines, (first, second), strict=True)
    )


def test_grayscale_input_and_blank_page():
    gray = cv2.cvtColor(card_with_text_lines(), cv2.COLOR_BGR2GRAY)
    assert len(legacy_lines(gray)) == 2
    assert legacy_lines(np.full((540, 856, 3), 255, np.uint8)) == []
