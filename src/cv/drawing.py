"""Draw boxes on images for the visual outputs."""

import cv2
import numpy as np

PixelBox = tuple[int, int, int, int]


def draw_boxes(
    image: np.ndarray,
    boxes: list[tuple[str, PixelBox]],
    color: tuple[int, int, int] = (0, 0, 255),
) -> np.ndarray:
    """Labelled rectangles (BGR red by default) on a copy of the image."""
    vis = image.copy()
    for label, (x1, y1, x2, y2) in boxes:
        cv2.rectangle(vis, (x1, y1), (x2, y2), color, 2)
        cv2.putText(
            vis, label, (x1, max(y1 - 4, 12)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1
        )
    return vis


def to_pixels(box: tuple[float, float, float, float], image: np.ndarray) -> PixelBox:
    h, w = image.shape[:2]
    x1, y1, x2, y2 = box
    return (round(x1 * w), round(y1 * h), round(x2 * w), round(y2 * h))
