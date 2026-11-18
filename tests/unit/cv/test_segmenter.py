from pathlib import Path
import cv2
import numpy as np
import pytest

from src.cv.segmenter import SegmentResult, segment


def test_segment_real_image_success():
    sample_path = Path("data/test_image2/id_3.jpeg")
    if not sample_path.exists():
        pytest.skip("Test sample id_3.jpeg not found")

    res: SegmentResult = segment(sample_path, template_name="national_id_v1")
    assert res.passed_quality_test is True
    assert res.rejection_reason is None
    assert isinstance(res.cropped_images, dict)
    assert "full_name_en" in res.cropped_images
    assert "id" in res.cropped_images
    assert "date_of_birth_en" in res.cropped_images


def test_segment_in_memory_numpy_array():
    sample_path = Path("data/test_image2/id_3.jpeg")
    if not sample_path.exists():
        pytest.skip("Test sample id_3.jpeg not found")

    # Load in-memory NumPy array directly
    raw_array = cv2.imread(str(sample_path))
    res: SegmentResult = segment(raw_array, template_name="national_id_v1")
    assert res.passed_quality_test is True
    assert isinstance(res.cropped_images, dict)
    assert "full_name_en" in res.cropped_images


def test_segment_rejects_dark_image(tmp_path):
    # Create dark image that fails quality test
    dark_path = tmp_path / "dark.png"
    cv2.imwrite(str(dark_path), np.full((400, 400, 3), 15, dtype=np.uint8))

    res: SegmentResult = segment(dark_path, template_name="national_id_v1")
    assert res.passed_quality_test is False
    assert res.cropped_images is None
    assert res.rejection_reason is not None
    assert any("dark" in r.lower() for r in res.rejection_reason)
