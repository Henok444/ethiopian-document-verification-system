"""Compare recognizers on handwritten value crops.

The crop list (image, box, script, optional truth) lives in
experiment/output/handwriting/crops.csv; it is not committed because it holds
real people's data.

    .venv/bin/python experiment/handwriting_compare.py            # crops + all models
    .venv/bin/python experiment/handwriting_compare.py --crops-only

Writes experiment/output/handwriting/: crops/*.png, crops_sheet.png, results.csv
Models:
  geez:  surya_ethiopic (current), beeface_fidel (handwriting-trained, CTC)
  latin: ensemble_eng (current Tesseract/Paddle), trocr_small, trocr_base
"""

import argparse
import csv
import importlib.util
import json
import re
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT = ROOT / "experiment" / "output" / "handwriting"
SPEC = OUT / "crops.csv"
BEEFACE_REPO = "Beeface/amharic-fidel-ocr-student"


def load_crops():
    with open(SPEC, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    (OUT / "crops").mkdir(parents=True, exist_ok=True)
    for row in rows:
        image = cv2.imread(str(ROOT / row["image"]))
        x1, y1, x2, y2 = (int(row[k]) for k in ("x1", "y1", "x2", "y2"))
        row["crop"] = image[y1:y2, x1:x2]
        cv2.imwrite(str(OUT / "crops" / f"{row['id']}.png"), row["crop"])
    return rows


def contact_sheet(rows):
    width = max(r["crop"].shape[1] for r in rows)
    parts = []
    for r in rows:
        label = np.full((20, width, 3), 255, np.uint8)
        cv2.putText(label, r["id"], (3, 15), 0, 0.5, (0, 0, 255), 1)
        crop = np.full((r["crop"].shape[0], width, 3), 255, np.uint8)
        crop[:, : r["crop"].shape[1]] = r["crop"]
        parts += [label, crop]
    cv2.imwrite(str(OUT / "crops_sheet.png"), np.vstack(parts))


# --- recognizers: each takes a BGR crop and returns text -----------------------


def surya_ethiopic():
    from src.ocr.surya_backend import SuryaEthiopicOCR

    engine = SuryaEthiopicOCR()
    return lambda crop: engine.recognize(crop, lang="amh").text


def ensemble_eng():
    from src.ocr.ensemble import EnsembleOCR

    engine = EnsembleOCR()
    return lambda crop: engine.recognize(crop, lang="eng", psm=7).text


def trocr(size):
    def build():
        import torch
        from PIL import Image
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel

        name = f"microsoft/trocr-{size}-handwritten"
        processor = TrOCRProcessor.from_pretrained(name)
        model = VisionEncoderDecoderModel.from_pretrained(name).eval()

        def read(crop):
            image = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
            pixels = processor(images=image, return_tensors="pt").pixel_values
            with torch.inference_mode():
                ids = model.generate(pixels, max_new_tokens=48)
            return processor.batch_decode(ids, skip_special_tokens=True)[0]

        return read

    return build


def beeface_fidel():
    """Beeface model code is loaded from the HF cache (not copied into the repo:
    no licence is stated). Weights load with weights_only=True so the checkpoint
    cannot run code."""
    import torch
    from huggingface_hub import hf_hub_download
    from PIL import Image

    model_py = hf_hub_download(BEEFACE_REPO, "model.py")
    vocab = json.loads(
        Path(hf_hub_download(BEEFACE_REPO, "vocab.json")).read_text(encoding="utf-8")
    )
    spec = importlib.util.spec_from_file_location("beeface_model", model_py)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    model = module.AmharicRecognizer(
        vocab_size_incl_blank=vocab["vocab_size_incl_blank"],
        blank_idx=vocab["blank_idx"],
        use_aux_nrtr=False,
    )
    checkpoint = torch.load(
        hf_hub_download(BEEFACE_REPO, "best_inference.pt"),
        map_location="cpu",
        weights_only=True,
    )
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    model.eval()
    idx_to_char = {int(k): v for k, v in vocab["idx_to_char"].items()}

    def read(crop):
        # Same preprocessing as the model's own inference.py.
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        dark_columns = np.where((gray < 245).sum(axis=0) >= 5)[0]
        if len(dark_columns):
            left = max(int(dark_columns.min()) - 16, 0)
            right = min(int(dark_columns.max()) + 17, gray.shape[1])
            gray = gray[:, left:right]
        h, w = gray.shape
        width = max(1, round(w * 48 / h))
        image = Image.fromarray(gray).resize((width, 48), Image.Resampling.BICUBIC)
        array = (np.asarray(image, dtype=np.float32) / 255.0 - 0.5) / 0.5
        tensor = torch.from_numpy(array)[None, None]
        with torch.inference_mode():
            ids = model.ctc_decode_greedy(tensor, pixel_widths=torch.tensor([width]))
        return "".join(idx_to_char.get(i, "") for i in ids[0])

    return read


MODELS = {
    "geez": {"surya_ethiopic": surya_ethiopic, "beeface_fidel": beeface_fidel},
    "latin": {
        "ensemble_eng": ensemble_eng,
        "trocr_small": trocr("small"),
        "trocr_base": trocr("base"),
    },
}


def _normalize(text):
    """Lowercase, one kind of date separator, single spaces."""
    text = re.sub(r"[|,\\\-.]", "/", text.strip().lower())
    return re.sub(r"\s+", " ", text)


def cer(truth, text):
    import jiwer

    if not truth:
        return ""
    return round(jiwer.cer(_normalize(truth), _normalize(text) or " "), 3)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--crops-only", action="store_true")
    args = parser.parse_args()

    rows = load_crops()
    contact_sheet(rows)
    print(f"{len(rows)} crops -> {OUT / 'crops'}, sheet -> {OUT / 'crops_sheet.png'}")
    if args.crops_only:
        return

    results = []
    for script, models in MODELS.items():
        crops = [r for r in rows if r["script"] == script]
        for name, build in models.items():
            start = time.time()
            read = build()
            for r in crops:
                text = read(r["crop"])
                results.append(
                    {
                        "id": r["id"],
                        "script": script,
                        "model": name,
                        "text": text,
                        "truth": r["truth"],
                        "truth_is_approx": r["truth_is_approx"],
                        "cer": cer(r["truth"], text),
                    }
                )
            print(f"{name}: {len(crops)} crops in {time.time() - start:.0f}s")

    with open(OUT / "results.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)

    for script in MODELS:
        print(f"\n=== {script}")
        for r in rows:
            if r["script"] != script:
                continue
            print(f"{r['id']}  truth={r['truth']!r}")
            for res in results:
                if res["id"] == r["id"]:
                    print(
                        f"    {res['model']:15s} cer={res['cer']!s:6s} {res['text']!r}"
                    )
        for name in MODELS[script]:
            scored = [
                res["cer"]
                for res in results
                if res["model"] == name and res["cer"] != ""
            ]
            if scored:
                print(
                    f"  mean CER {name}: {sum(scored) / len(scored):.3f} "
                    f"({len(scored)} crops with truth)"
                )
    print(f"\nresults -> {OUT / 'results.csv'}")


if __name__ == "__main__":
    main()
