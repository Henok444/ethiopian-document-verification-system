"""Read land certificate lines with one recognizer chosen by the document's language."""

from dataclasses import dataclass
from enum import StrEnum

from src.cv_for_land_certificate_document.line_detector import TextLine
from src.ocr.base import BaseOCR
from src.ocr.ensemble import EnsembleOCR

# Real lines measured at most ~8 characters per unit of crop aspect (width/height);
# Surya's invented sentences on blank or noisy crops measured 11.7 and above.
MAX_CHARS_PER_ASPECT = 9.0
MAX_CHARS_SLACK = 4
MIN_LINE_HEIGHT = 8
MIN_LINE_WIDTH = 6


class Language(StrEnum):
    AMHARIC = "amharic"
    AFAAN_OROMO = "afaan_oromo"


# Afaan Oromo is Latin script; no Oromo model is installed, so the English
# Tesseract/Paddle ensemble reads it.
_ENGINE_LANG = {Language.AMHARIC: "amh", Language.AFAAN_OROMO: "eng"}


@dataclass
class OCRLine:
    text: str
    confidence: float
    bbox: tuple[int, int, int, int]


def is_plausible_length(text: str, width: int, height: int) -> bool:
    chars = len(text.replace(" ", ""))
    return chars <= MAX_CHARS_PER_ASPECT * width / height + MAX_CHARS_SLACK


class LandCertificateOCR:
    def __init__(self, engine: BaseOCR | None = None):
        self.engine = engine or EnsembleOCR()

    def read(self, lines: list[TextLine], language: Language) -> list[OCRLine]:
        """Recognize every line; drop empty, too-small, and invented-text lines."""
        lang = _ENGINE_LANG[language]
        result = []
        for line in lines:
            h, w = line.crop.shape[:2]
            if h < MIN_LINE_HEIGHT or w < MIN_LINE_WIDTH:
                continue
            ocr = self.engine.recognize(line.crop, lang=lang, psm=7)
            text = ocr.text.strip()
            if text and is_plausible_length(text, w, h):
                result.append(
                    OCRLine(text=text, confidence=ocr.confidence, bbox=line.bbox)
                )
        return result
