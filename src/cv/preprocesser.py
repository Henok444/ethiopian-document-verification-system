from dataclasses import dataclass
import numpy as np
import cv2

@dataclass
class PreprocessedImage:
    gray: np.ndarray       # Normalized grayscale image (for OCR models)
    binary: np.ndarray     # Inverted binary image (text=white, background=black for morphological dilation)
    threshold_value: float # The threshold used (e.g. Otsu's optimal value)

def preprocess_document(
    image: np.ndarray,
    # Any parameters you want to expose (e.g., blur kernel, threshold method)
) -> PreprocessedImage:
    """
    Normalizes a document image into clean grayscale and binary representations.
    """
    