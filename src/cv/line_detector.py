"""Layout-agnostic text-line detection with docTR (db_resnet50)."""

from dataclasses import dataclass
from functools import cache

import cv2
import numpy as np


@dataclass
class TextLine:
    bbox: tuple[int, int, int, int]  # x1, y1, x2, y2 in pixels, padding included
    crop: np.ndarray


@cache
def _predictor():
    from doctr.models import ocr_predictor

    # The recognition head is unused; docTR needs it to group words into lines.
    return ocr_predictor(
        det_arch="db_resnet50",
        reco_arch="crnn_mobilenet_v3_small",
        pretrained=True,
        resolve_lines=True,
        resolve_blocks=False,
    )


def _reading_order(boxes: list[tuple[int, int, int, int]]):
    if not boxes:
        return boxes
    band = max(1, int(np.median([y2 - y1 for _, y1, _, y2 in boxes]) // 2))
    return sorted(boxes, key=lambda b: ((b[1] + b[3]) // 2 // band, b[0]))


def detect_lines(image: np.ndarray, pad: int = 4) -> list[TextLine]:
    """Detect text lines on a BGR or grayscale image, returned in reading order."""
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    h, w = image.shape[:2]
    page = _predictor()([cv2.cvtColor(image, cv2.COLOR_BGR2RGB)]).pages[0]

    boxes = []
    for block in page.blocks:
        for line in block.lines:
            (x1, y1), (x2, y2) = line.geometry
            boxes.append(
                (
                    max(int(x1 * w) - pad, 0),
                    max(int(y1 * h) - pad, 0),
                    min(int(x2 * w) + pad, w),
                    min(int(y2 * h) + pad, h),
                )
            )

    return [
        TextLine(bbox=b, crop=image[b[1] : b[3], b[0] : b[2]].copy())
        for b in _reading_order(boxes)
    ]
