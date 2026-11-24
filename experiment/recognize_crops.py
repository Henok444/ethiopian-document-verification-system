"""Run the fine-tuned Surya Ethiopic recognizer on every line crop in a folder.

Run: .venv/bin/python experiment/recognize_crops.py experiment/output/crops/doctr/k [more dirs...]
Writes <dir>/result.txt
"""
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ocr.surya_backend import SuryaEthiopicOCR  # noqa: E402

predictor = SuryaEthiopicOCR()._get_predictor()
for d in map(Path, sys.argv[1:]):
    files = sorted(d.glob("line_*.png"))
    crops = [Image.open(f).convert("RGB") for f in files]
    texts, confs = predictor.batch_recognition(crops, [["am"]] * len(crops))
    lines = [f"{f.name}  conf={c if c is None else round(float(c), 2)}  | {t}" for f, t, c in zip(files, texts, confs)]
    (d / "result.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"=== {d.name} ===")
    print("\n".join(lines))
