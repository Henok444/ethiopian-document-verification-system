from pathlib import Path

import cv2
import numpy as np

from src.cv_for_land_certificate_document.line_detector import TextLine, detect_lines


def segment(img: np.ndarray | Path | str) -> list[TextLine]:
    if isinstance(img, (str, Path)):
        image = cv2.imread(str(img))
        if image is None:
            raise FileNotFoundError(f"Could not load image from {img}")
    elif isinstance(img, np.ndarray):
        image = img
    else:
        raise TypeError(f"Expected np.ndarray, Path, or str, got {type(img)}")

    return detect_lines(image)
