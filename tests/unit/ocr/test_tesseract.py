from pathlib import Path

import cv2
import numpy as np
import pytest

from src.ocr.base import OCRResult
from src.ocr.tesseract_backend import TesseractOCR


def test_tesseract_real_crop():
    sample_path = Path("tests/data/full_name_en.png")
    if not sample_path.exists():
        pytest.skip("full_name_en.png not found")

    image = cv2.imread(str(sample_path))
    engine = TesseractOCR()
    res: OCRResult = engine.recognize(image, lang="eng", psm=7)

    assert isinstance(res, OCRResult)
    assert res.engine == "tesseract"
    assert "Test" in res.text
    assert 0.0 <= res.confidence <= 1.0
    assert res.confidence >= 0.85
    assert len(res.blocks) >= 1
    for b in res.blocks:
        assert b.confidence <= 1.0


def test_tesseract_blank_image_handles_safely():
    # Pure white image: zero text
    blank = np.full((50, 200, 3), 255, dtype=np.uint8)
    engine = TesseractOCR()
    res: OCRResult = engine.recognize(blank, lang="eng", psm=7)

    assert isinstance(res, OCRResult)
    assert res.text == ""
    assert res.confidence == 0.0
    assert len(res.blocks) == 0
