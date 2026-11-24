"""Layout-agnostic OCR: Surya line detection -> per-line crops -> fine-tuned Ethiopic recognizer.

Usage: python experiment/line_detect_ocr.py data/test_image/k.png [more images...]
"""
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.ocr.surya_backend import SuryaEthiopicOCR  # noqa: E402

OUT = Path(__file__).resolve().parent / "output"
PAD = 4


def reading_order(boxes):
    """Group boxes into rows by vertical overlap, then sort rows top-down and boxes left-right."""
    boxes = sorted(boxes, key=lambda b: (b[1] + b[3]) / 2)
    rows = []
    for b in boxes:
        cy = (b[1] + b[3]) / 2
        for row in rows:
            ry1, ry2 = row["y1"], row["y2"]
            if ry1 <= cy <= ry2:
                row["boxes"].append(b)
                break
        else:
            rows.append({"y1": b[1], "y2": b[3], "boxes": [b]})
    ordered = []
    for row in rows:
        ordered.append(sorted(row["boxes"], key=lambda b: b[0]))
    return ordered


def run(img_path: Path, detector, recognizer):
    name = img_path.stem
    out_dir = OUT / name
    (out_dir / "lines").mkdir(parents=True, exist_ok=True)

    pil = Image.open(img_path).convert("RGB")
    W, H = pil.size

    t0 = time.time()
    det = detector([pil.copy()])[0]
    t_det = time.time() - t0
    boxes = [tuple(int(v) for v in p.bbox) for p in det.bboxes]
    rows = reading_order(boxes)

    crops, flat = [], []
    for row in rows:
        for (x1, y1, x2, y2) in row:
            x1, y1 = max(x1 - PAD, 0), max(y1 - PAD, 0)
            x2, y2 = min(x2 + PAD, W), min(y2 + PAD, H)
            crops.append(pil.crop((x1, y1, x2, y2)))
            flat.append((x1, y1, x2, y2))

    predictor = recognizer._get_predictor()
    t0 = time.time()
    texts, confs = predictor.batch_recognition(crops, [["am"]] * len(crops))
    t_rec = time.time() - t0

    t0 = time.time()
    full_text, full_conf = predictor.batch_recognition([pil], [["am"]])
    t_full = time.time() - t0

    vis = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
    lines_out = []
    i = 0
    for r, row in enumerate(rows):
        row_txt = []
        for _ in row:
            x1, y1, x2, y2 = flat[i]
            crops[i].save(out_dir / "lines" / f"line_{i:03d}.png")
            cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 0, 255), 2)
            cv2.putText(vis, str(i), (x1, max(y1 - 3, 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 0, 0), 1)
            conf = confs[i] if confs[i] is not None else float("nan")
            lines_out.append(f"[{i:03d}] row={r:02d} conf={conf:.2f} | {texts[i]}")
            row_txt.append(texts[i])
            i += 1
        lines_out.append("")
    cv2.imwrite(str(out_dir / "boxes.png"), vis)

    report = [
        f"image: {img_path}  size={W}x{H}",
        f"detected lines: {len(flat)}  rows: {len(rows)}",
        f"time: detection={t_det:.1f}s  recognition({len(crops)} crops)={t_rec:.1f}s  full-page={t_full:.1f}s",
        "",
        "=== BASELINE: whole image straight into recognizer ===",
        f"conf={full_conf[0]}",
        str(full_text[0]),
        "",
        "=== DETECT -> CROP -> RECOGNIZE (reading order) ===",
        *lines_out,
    ]
    (out_dir / "result.txt").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    from surya.detection import DetectionPredictor

    detector = DetectionPredictor()
    recognizer = SuryaEthiopicOCR()
    for p in sys.argv[1:]:
        run(Path(p), detector, recognizer)
