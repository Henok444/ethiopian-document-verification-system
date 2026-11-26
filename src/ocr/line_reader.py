"""Read detected text lines with a chosen recognizer."""

from dataclasses import dataclass, field

import numpy as np

from src.cv.line_detector import TextLine
from src.ocr.engines import Recognizer

# Real lines measured at most ~8 characters per unit of crop aspect (width/height);
# Surya's invented sentences on blank or noisy crops measured 11.7 and above.
MAX_CHARS_PER_ASPECT = 9.0
MAX_CHARS_SLACK = 4
MIN_LINE_HEIGHT = 8
MIN_LINE_WIDTH = 6


@dataclass
class OCRLine:
    text: str
    confidence: float
    bbox: tuple[int, int, int, int]
    crop: np.ndarray | None = field(default=None, repr=False, compare=False)
    alt_text: str = ""  # second reading, used only to find labels Surya garbles
    line_id: int = -1  # index of the detected line


@dataclass
class LineReading:
    """Every detected line, kept or not, for the OCR-text output."""

    line_id: int
    status: str  # kept | dropped_too_small | dropped_empty | dropped_invented_text
    text: str = ""
    confidence: float = 0.0
    alt_text: str = ""


def is_plausible_length(text: str, width: int, height: int) -> bool:
    chars = len(text.replace(" ", ""))
    return chars <= MAX_CHARS_PER_ASPECT * width / height + MAX_CHARS_SLACK


def read_lines(
    lines: list[TextLine],
    recognize: Recognizer,
    label_recognize: Recognizer | None = None,
) -> tuple[list[OCRLine], list[LineReading]]:
    """Recognize every line; drop empty, too-small, and invented-text lines."""
    kept, readings = [], []
    for line_id, line in enumerate(lines):
        h, w = line.crop.shape[:2]
        if h < MIN_LINE_HEIGHT or w < MIN_LINE_WIDTH:
            readings.append(LineReading(line_id, "dropped_too_small"))
            continue
        ocr = recognize(line.crop)
        text = ocr.text.strip()
        if not text:
            readings.append(LineReading(line_id, "dropped_empty", confidence=0.0))
            continue
        if not is_plausible_length(text, w, h):
            readings.append(
                LineReading(line_id, "dropped_invented_text", text, ocr.confidence)
            )
            continue
        alt_text = label_recognize(line.crop).text.strip() if label_recognize else ""
        readings.append(LineReading(line_id, "kept", text, ocr.confidence, alt_text))
        kept.append(
            OCRLine(text, ocr.confidence, line.bbox, line.crop, alt_text, line_id)
        )
    return kept, readings


def reread(line: OCRLine, recognize: Recognizer) -> OCRLine:
    """Read a line again with another recognizer (e.g. digits on a Ge'ez page)."""
    if line.crop is None:
        return line
    ocr = recognize(line.crop)
    return OCRLine(
        ocr.text.strip(), ocr.confidence, line.bbox, line.crop, line_id=line.line_id
    )
