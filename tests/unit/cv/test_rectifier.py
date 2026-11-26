from pathlib import Path

import cv2
import numpy as np
import pytest

from src.cv.rectifier import RectifyResult, rectify_document


def test_rectify_real_image_corners_detected():
    sample_path = Path("data/test_image2/id_3.jpeg")
    if not sample_path.exists():
        pytest.skip("Test sample id_3.jpeg not found")

    image = cv2.imread(str(sample_path))
    res: RectifyResult = rectify_document(image, target_width=856, target_height=540)

    assert res.corners_found is True
    assert res.corners is not None
    assert res.corners.shape == (4, 2)
    assert res.confidence >= 0.70
    assert res.warped.shape == (540, 856, 3)


def test_rectify_fallback_on_flat_image():
    # Synthetic flat white image without document corners
    flat_img = np.full((600, 800, 3), 200, dtype=np.uint8)
    res: RectifyResult = rectify_document(flat_img, target_width=856, target_height=540)

    # Low confidence on flat image triggers safe fallback
    assert res.warped.shape == (540, 856, 3)
