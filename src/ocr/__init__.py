"""OCR engines and multi-backend ensemble for Ethiopian Document Verification."""
from .base import BaseOCR, OCRResult, TextBlock
from .tesseract_backend import TesseractOCR

__all__ = ["BaseOCR", "OCRResult", "TextBlock", "TesseractOCR"]
