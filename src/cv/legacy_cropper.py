"""The original OpenCV line cropper (legacy/auto_cropper_system/crop.py).

Same steps and settings as the legacy script, returning line crops instead of
writing images: threshold, blank out large blobs, smear text horizontally so
each line becomes one blob, then keep line-shaped boxes. No trained model.
"""

import cv2
import numpy as np

from src.cv.line_detector import TextLine

THRESHOLD = 110
# Large blobs (photo, logo, big letters) are blanked out before smearing.
BLOB_MIN_W, BLOB_MIN_H, BLOB_MAX_W_RATIO, BLOB_MIN_AREA = 5, 10, 0.8, 700
SMEAR_KERNEL = (40, 1)  # width, height: joins the letters of one line
LINE_MIN_W, LINE_MIN_H, LINE_MAX_W_RATIO, LINE_MAX_AREA = 50, 5, 0.8, 500_000
COLUMN_BUCKET = 100  # legacy reading order: by column bucket, then top to bottom
PAD = 5


def _boxes(binary: np.ndarray) -> list[tuple[int, int, int, int]]:
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return [cv2.boundingRect(c) for c in contours]


def legacy_lines(image: np.ndarray) -> list[TextLine]:
    """Crop text lines from a BGR or grayscale image with the legacy method."""
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    _, bw = cv2.threshold(gray, THRESHOLD, 225, cv2.THRESH_BINARY_INV)
    H, W = image.shape[:2]

    # 1. Blank out large blobs so they do not merge with text when smeared.
    cleaned = bw.copy()
    for x, y, w, h in _boxes(bw):
        if (
            BLOB_MIN_W <= w <= BLOB_MAX_W_RATIO * W
            and h >= BLOB_MIN_H
            and w * h > BLOB_MIN_AREA
        ):
            cleaned[y : y + h, x : x + w] = 0

    # 2. Smear horizontally; each text line becomes one blob.
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, SMEAR_KERNEL)
    smeared = cv2.dilate(cleaned, kernel)

    # 3. Keep wide, line-shaped boxes.
    lines = [
        (x, y, w, h)
        for x, y, w, h in _boxes(smeared)
        if LINE_MIN_W <= w <= LINE_MAX_W_RATIO * W
        and h >= LINE_MIN_H
        and w > 2 * h
        and w * h < LINE_MAX_AREA
    ]
    lines.sort(key=lambda b: (b[0] // COLUMN_BUCKET, b[1]))

    result = []
    for x, y, w, h in lines:
        x1, y1 = max(x - PAD, 0), max(y - PAD, 0)
        x2, y2 = min(x + w + PAD, W), min(y + h + PAD, H)
        result.append(TextLine(bbox=(x1, y1, x2, y2), crop=image[y1:y2, x1:x2].copy()))
    return result
