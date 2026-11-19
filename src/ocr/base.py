from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional
import numpy as np


@dataclass
class TextBlock:
    """Represents a single detected word or line with its confidence and bounding box."""
    text: str
    confidence: float  # Normalized between 0.0 and 1.0
    bbox: Optional[List[int]] = None  # [x1, y1, x2, y2] relative to the cropped image


@dataclass
class OCRResult:
    """Standardized output returned by any OCR backend."""
    text: str                                    # Full recognized text (stripped)
    confidence: float                            # Overall confidence score (0.0 to 1.0)
    blocks: List[TextBlock] = field(default_factory=list) # Individual word/line blocks
    engine: str = "base"                         # Engine identifier ("tesseract", "paddleocr", "ensemble")


class BaseOCR(ABC):
    """
    Abstract Base Class for OCR engines.
    Every engine (Tesseract, PaddleOCR, Ensemble) must implement this interface.
    """

    @abstractmethod
    def recognize(
        self,
        image: np.ndarray,
        lang: str = "eng",
        psm: int = 7,
    ) -> OCRResult:
        """
        Recognize text from an image (grayscale or BGR numpy array).

        Parameters
        ----------
        image : np.ndarray
            Cropped field image.
        lang : str
            Language code (e.g. "eng", "amh", or "amh+eng").
        psm : int
            Page segmentation mode (default 7: single text line).

        Returns
        -------
        OCRResult
            Standardized result containing text, confidence, and blocks.
        """
        pass
