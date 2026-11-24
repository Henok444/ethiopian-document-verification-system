"""PaddleOCR DB text detector (detection only). Uses the project .venv where paddleocr is installed.

Run: .venv/bin/python experiment/paddle_line_detect.py IMG [IMG...]
"""
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_line_detectors import OUT, draw  # noqa: E402

from paddleocr import PaddleOCR  # noqa: E402

ocr = PaddleOCR(use_angle_cls=False, lang="en", rec=False, show_log=False)
for p in sys.argv[1:]:
    img = cv2.imread(p)
    res = ocr.ocr(img, det=True, rec=False, cls=False)[0] or []
    draw(img, res, OUT / "paddle_db" / f"{Path(p).stem}.png")
    print(f"paddle_db {Path(p).stem} lines={len(res)}")
