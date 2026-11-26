"""OCR engines and multi-backend ensemble for Ethiopian Document Verification."""

from .base import BaseOCR, OCRResult, TextBlock
from .ensemble import EnsembleOCR
from .paddleocr_backend import PaddleOCR_Backend
from .paddleocr_backend import PaddleOCR_Backend as PaddleOCRBackend
from .tesseract_backend import TesseractOCR

__all__ = [
    "BaseOCR",
    "OCRResult",
    "TextBlock",
    "TesseractOCR",
    "PaddleOCR_Backend",
    "PaddleOCRBackend",
    "EnsembleOCR",
]
