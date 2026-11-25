"""Land certificate OCR: one recognizer per document, chosen by its language."""

from .reader import LandCertificateOCR, Language, OCRLine

__all__ = ["Language", "LandCertificateOCR", "OCRLine"]
