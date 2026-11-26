"""OCR engine choice: which recognizer reads a crop, given the document language."""

from collections.abc import Callable
from enum import StrEnum
from functools import cache

import numpy as np

from src.ocr.base import OCRResult
from src.ocr.ensemble import EnsembleOCR

Recognizer = Callable[[np.ndarray], OCRResult]


class Language(StrEnum):
    AMHARIC = "amharic"
    AFAAN_OROMO = "afaan_oromo"
    ENGLISH = "english"


class OcrEngine(StrEnum):
    AUTO = "auto"
    SURYA = "surya"
    PADDLE = "paddle"
    TESSERACT = "tesseract"
    ENSEMBLE = "ensemble"


ENGINE_LABELS = {
    OcrEngine.AUTO: "Auto (Surya for Amharic, Paddle+Tesseract for Latin)",
    OcrEngine.SURYA: "Surya Ethiopic (Ge'ez script)",
    OcrEngine.PADDLE: "PaddleOCR (Latin script)",
    OcrEngine.TESSERACT: "Tesseract (Amharic or English model)",
    OcrEngine.ENSEMBLE: "Ensemble (Surya for Amharic, best of Paddle/Tesseract)",
}


def is_geez(language: Language) -> bool:
    return language == Language.AMHARIC


def _tesseract_lang(language: Language) -> str:
    return "amh" if is_geez(language) else "eng"


@cache
def _models() -> EnsembleOCR:
    """Surya, Paddle and Tesseract, loaded once and shared by every request."""
    return EnsembleOCR()


def resolve(engine: OcrEngine, language: Language) -> OcrEngine:
    if engine == OcrEngine.AUTO:
        return OcrEngine.SURYA if is_geez(language) else OcrEngine.ENSEMBLE
    return engine


def recognizer(engine: OcrEngine, language: Language) -> Recognizer:
    """A function reading one crop with the chosen engine."""
    models = _models()
    lang = _tesseract_lang(language)
    match resolve(engine, language):
        case OcrEngine.SURYA:
            return lambda image: models.surya.recognize(image, lang="amh")
        case OcrEngine.PADDLE:
            return lambda image: models.paddle.recognize(image)
        case OcrEngine.TESSERACT:
            return lambda image: models.tesseract.recognize(image, lang=lang, psm=7)
        case _:
            return lambda image: models.recognize(image, lang=lang, psm=7)


def label_recognizer(language: Language) -> Recognizer | None:
    """A second reading used only to find printed labels (Surya garbles them)."""
    if not is_geez(language):
        return None
    models = _models()
    return lambda image: models.tesseract.recognize(image, lang="amh", psm=7)


def latin_recognizer() -> Recognizer:
    """Reads digits and Latin codes (IDs, areas) printed on Ge'ez documents."""
    models = _models()
    return lambda image: models.recognize(image, lang="eng", psm=7)
