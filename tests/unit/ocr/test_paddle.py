from pathlib import Path

import cv2
import numpy as np
import pytest

from src.ocr.base import OCRResult
from src.ocr.paddleocr_backend import PaddleOCR_Backend


def test_paddleocr_real_crop():
    sample_path = Path("tests/data/full_name_en.png")
    if not sample_path.exists():
        pytest.skip("full_name_en.png not found")

    image = cv2.imread(str(sample_path))
    engine = PaddleOCR_Backend()
    res: OCRResult = engine.recognize(image)

    assert isinstance(res, OCRResult)
    assert res.engine == "paddleocr"
    assert "Test" in res.text
    assert 0.0 <= res.confidence <= 1.0
    assert res.confidence >= 0.85
    assert len(res.blocks) >= 1


def test_paddleocr_blank_image_safe():
    blank = np.full((50, 200, 3), 255, dtype=np.uint8)
    engine = PaddleOCR_Backend()
    res: OCRResult = engine.recognize(blank)

    assert isinstance(res, OCRResult)
    assert res.text == ""
    assert res.confidence == 0.0
    assert len(res.blocks) == 0
