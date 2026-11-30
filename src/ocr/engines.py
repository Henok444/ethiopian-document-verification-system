"""OCR engine choice: which recognizer reads a crop, given the document language."""

from collections.abc import Callable
from enum import StrEnum
from functools import cache

import numpy as np

from src.ocr.base import OCRResult
from src.ocr.ensemble import EnsembleOCR
from src.ocr.mineru_backend import MinerUOCR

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
    MINERU = "mineru"


ENGINE_LABELS = {
    OcrEngine.AUTO: "Auto (Surya for Amharic, Paddle+Tesseract for Latin)",
    OcrEngine.SURYA: "Surya Ethiopic (Ge'ez script)",
    OcrEngine.PADDLE: "PaddleOCR (Latin script)",
    OcrEngine.TESSERACT: "Tesseract (Amharic or English model)",
    OcrEngine.ENSEMBLE: "Ensemble (Surya for Amharic, best of Paddle/Tesseract)",
    OcrEngine.MINERU: "MinerU2.5-Pro (Latin script; slow on CPU, loads on first use)",
}


def is_geez(language: Language) -> bool:
    return language == Language.AMHARIC


def _tesseract_lang(language: Language) -> str:
    return "amh" if is_geez(language) else "eng"


@cache
def _models() -> EnsembleOCR:
    """Surya, Paddle and Tesseract, loaded once and shared by every request."""
    return EnsembleOCR()


@cache
def _mineru() -> MinerUOCR:
    """One MinerU worker process, started on first use and shared."""
    return MinerUOCR()


def resolve(engine: OcrEngine, language: Language) -> OcrEngine:
    if engine == OcrEngine.AUTO:
        return OcrEngine.SURYA if is_geez(language) else OcrEngine.ENSEMBLE
    return engine


def recognizer(engine: OcrEngine, language: Language) -> Recognizer:
    """A function reading one crop with the chosen engine."""
    engine = resolve(engine, language)
    if engine == OcrEngine.MINERU:
        mineru = _mineru()
        return lambda image: mineru.recognize(image)
    models = _models()
    lang = _tesseract_lang(language)
    match engine:
        case OcrEngine.SURYA:
            return lambda image: models.surya.recognize(image, lang="amh")
        case OcrEngine.PADDLE:
            return lambda image: models.paddle.recognize(image)
        case OcrEngine.TESSERACT:
            return lambda image: models.tesseract.recognize(image, lang=lang, psm=7)
        case _:
            return lambda image: models.recognize(image, lang=lang, psm=7)


def label_recognizers(language: Language) -> tuple[Recognizer, ...]:
    """Extra readings used only to find printed labels.

    Surya garbles printed labels, and Ethiopian IDs print them in two languages
    ("ሙሉ ስም / First, Middle, Surname"), so Amharic documents are also read with
    Tesseract's Amharic and English models. Latin-script documents need none.
    """
    if not is_geez(language):
        return ()
    tesseract = _models().tesseract
    return (
        lambda image: tesseract.recognize(image, lang="amh", psm=7),
        lambda image: tesseract.recognize(image, lang="eng", psm=7),
    )


def script_recognizer() -> Recognizer:
    """One Amharic+English reading, used only to tell a line's script."""
    tesseract = _models().tesseract
    return lambda image: tesseract.recognize(image, lang="amh+eng", psm=7)


def latin_recognizer() -> Recognizer:
    """Reads digits and Latin codes (IDs, areas) printed on Ge'ez documents."""
    models = _models()
    return lambda image: models.recognize(image, lang="eng", psm=7)
