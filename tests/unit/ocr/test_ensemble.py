from pathlib import Path
import cv2
import numpy as np
import pytest

from src.ocr.base import BaseOCR, OCRResult, TextBlock
from src.ocr.ensemble import EnsembleOCR


def test_ensemble_real_crop_english():
    sample_path = Path("src/ocr/full_name_en.png")
    if not sample_path.exists():
        pytest.skip("full_name_en.png not found")

    image = cv2.imread(str(sample_path))
    ensemble = EnsembleOCR()
    res: OCRResult = ensemble.recognize(image, lang="eng", psm=7)

    assert isinstance(res, OCRResult)
    assert "Test" in res.text
    assert 0.0 <= res.confidence <= 1.0
    assert res.confidence >= 0.85


def test_ensemble_routes_amharic_to_tesseract(monkeypatch):
    class FakeTesseract(BaseOCR):
        def recognize(self, image, lang="eng", psm=7):
            return OCRResult(text="ሰላም", confidence=0.92, engine="tesseract")

    class FakePaddle(BaseOCR):
        def recognize(self, image, lang="eng", psm=7):
            raise AssertionError("Paddle should NOT be called for Amharic!")

    ensemble = EnsembleOCR(tesseract_engine=FakeTesseract(), paddle_engine=FakePaddle())
    dummy = np.zeros((50, 100, 3), dtype=np.uint8)
    res = ensemble.recognize(dummy, lang="amh")

    assert res.text == "ሰላም"
    assert res.engine == "tesseract"


def test_ensemble_blank_image_safe():
    blank = np.full((50, 200, 3), 255, dtype=np.uint8)
    ensemble = EnsembleOCR()
    res: OCRResult = ensemble.recognize(blank, lang="eng", psm=7)

    assert isinstance(res, OCRResult)
    assert res.confidence == 0.0
    assert res.text == ""
