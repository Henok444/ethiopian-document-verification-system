"""Save docTR (db_resnet50) line crops in reading order.

Run: experiment/.venv/bin/python experiment/export_doctr_crops.py IMG [IMG...]
Output: experiment/output/crops/doctr/<image>/line_XXX.png
"""
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_line_detectors import doctr_lines  # noqa: E402

OUT = Path(__file__).resolve().parent / "output" / "crops" / "doctr"
PAD = 4

images = [(Path(p).stem, cv2.imread(p)) for p in sys.argv[1:]]
for name, polys in doctr_lines(images):
    img = dict(images)[name]
    H, W = img.shape[:2]
    boxes = []
    for p in polys:
        xs, ys = [int(v[0]) for v in p], [int(v[1]) for v in p]
        boxes.append((min(xs), min(ys), max(xs), max(ys)))
    boxes.sort(key=lambda b: ((b[1] + b[3]) // 2 // 15, b[0]))
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    for i, (x1, y1, x2, y2) in enumerate(boxes):
        crop = img[max(y1 - PAD, 0):min(y2 + PAD, H), max(x1 - PAD, 0):min(x2 + PAD, W)]
        cv2.imwrite(str(d / f"line_{i:03d}.png"), crop)
    print(f"{name}: {len(boxes)} crops -> {d}")
