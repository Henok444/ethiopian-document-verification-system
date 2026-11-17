import cv2
import numpy as np
import pytest

from src.cv.quality import QualityResult, assess_image_quality


def create_synthetic_document(
    width: int = 400,
    height: int = 400,
    brightness: int = 150,
    add_edges: bool = True,
) -> np.ndarray:
    """Generate a clean synthetic document image with high-contrast text-like edges."""
    img = np.full((height, width, 3), brightness, dtype=np.uint8)
    if add_edges:
        # Draw high-frequency edges/lines to simulate sharp text
        for y in range(20, height - 20, 20):
            cv2.line(img, (20, y), (width - 20, y), (0, 0, 0), 2)
        cv2.putText(
            img,
            "ETHIOPIAN NATIONAL ID",
            (30, 60),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 0, 0),
            2,
        )
    return img


def test_valid_image_passes():
    img = create_synthetic_document(width=500, height=500, brightness=160, add_edges=True)
    res: QualityResult = assess_image_quality(img)
    assert res.is_valid is True
    assert len(res.rejection_reasons) == 0
    assert res.resolution == (500, 500)
    assert res.blur_score >= 80.0
    assert 50.0 <= res.brightness_score <= 220.0


def test_low_resolution_fails():
    img = create_synthetic_document(width=200, height=200)
    res: QualityResult = assess_image_quality(img, min_resolution=(300, 300))
    assert res.is_valid is False
    assert any("Resolution too low" in r for r in res.rejection_reasons)


def test_asymmetric_low_resolution_fails():
    # Height is sufficient (400), but width is too small (150)
    img = create_synthetic_document(width=150, height=400)
    res: QualityResult = assess_image_quality(img, min_resolution=(300, 300))
    assert res.is_valid is False
    assert any("Resolution too low" in r for r in res.rejection_reasons)


def test_blurry_image_fails():
    img = create_synthetic_document(width=500, height=500, brightness=150, add_edges=True)
    # Apply severe Gaussian blur
    blurred = cv2.GaussianBlur(img, (35, 35), 15.0)
    res: QualityResult = assess_image_quality(blurred, blur_threshold=80.0)
    assert res.is_valid is False
    assert any("blurry" in r.lower() for r in res.rejection_reasons)


def test_too_dark_fails():
    img = np.full((400, 400, 3), 20, dtype=np.uint8)  # Very dark image
    res: QualityResult = assess_image_quality(img)
    assert res.is_valid is False
    assert any("dark" in r.lower() for r in res.rejection_reasons)


def test_too_bright_fails():
    img = np.full((400, 400, 3), 245, dtype=np.uint8)  # Blown out flash glare
    res: QualityResult = assess_image_quality(img)
    assert res.is_valid is False
    assert any("overexposed" in r.lower() or "glary" in r.lower() for r in res.rejection_reasons)


def test_grayscale_2d_input_passes():
    img_bgr = create_synthetic_document(width=400, height=400, brightness=150, add_edges=True)
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    res: QualityResult = assess_image_quality(gray)
    assert res.is_valid is True
    assert res.resolution == (400, 400)
