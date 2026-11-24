"""Detection-only comparison of text-line detectors. Draws line polygons per model per image.

Run with the isolated venv:  experiment/.venv/bin/python experiment/compare_line_detectors.py IMG [IMG...]
Output: experiment/output/detect/<model>/<image>.png
"""
import sys
import time
from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).resolve().parent / "output" / "detect"


def draw(img, polys, path):
    vis = img.copy()
    for i, p in enumerate(polys):
        p = np.asarray(p, dtype=np.int32).reshape(-1, 1, 2)
        color = (0, 0, 255) if i % 2 == 0 else (0, 160, 0)
        cv2.polylines(vis, [p], True, color, 2)
        x, y = p[:, 0, 0].min(), p[:, 0, 1].min()
        cv2.putText(vis, str(i), (int(x), int(max(y - 3, 10))), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 0, 0), 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), vis)


def yolo_court(images):
    from huggingface_hub import hf_hub_download
    from ultralytics import YOLO

    w = hf_hub_download("Kansallisarkisto/court-records-textline-detection", "tuomiokirja_lines_05122023.pt")
    model = YOLO(w)
    for name, img in images:
        r = model.predict(img, imgsz=1280, conf=0.25, verbose=False)[0]
        polys = [m.astype(int) for m in r.masks.xy] if r.masks is not None else []
        yield name, polys


def doctr_lines(images):
    from doctr.models import ocr_predictor

    model = ocr_predictor(det_arch="db_resnet50", reco_arch="crnn_mobilenet_v3_small", pretrained=True,
                          resolve_lines=True, resolve_blocks=False)
    for name, img in images:
        h, w = img.shape[:2]
        page = model([cv2.cvtColor(img, cv2.COLOR_BGR2RGB)]).pages[0]
        polys = []
        for block in page.blocks:
            for line in block.lines:
                (x1, y1), (x2, y2) = line.geometry
                polys.append([[x1 * w, y1 * h], [x2 * w, y1 * h], [x2 * w, y2 * h], [x1 * w, y2 * h]])
        yield name, polys


MODELS = {"yolo_court_records": yolo_court, "doctr_db_resnet50": doctr_lines}

if __name__ == "__main__":
    images = [(Path(p).stem, cv2.imread(p)) for p in sys.argv[1:]]
    for mname, fn in MODELS.items():
        t0 = time.time()
        for name, polys in fn(images):
            img = dict(images)[name]
            draw(img, polys, OUT / mname / f"{name}.png")
            print(f"{mname:22s} {name:6s} lines={len(polys)}")
        print(f"{mname:22s} total {time.time() - t0:.1f}s")
