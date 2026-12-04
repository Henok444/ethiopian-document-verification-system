"""Save named crops of an image into a folder, with a labels.csv of their text.

The folder is the input the crop experiments expect: images plus a
labels.csv with the columns file,text (UTF-8 with BOM, so Excel keeps Amharic).
"""

import csv
import re
import zipfile
from pathlib import Path

import cv2
import numpy as np

LABELS = "labels.csv"
_UNSAFE = re.compile(r"[^\w\-.]+", re.UNICODE)


def safe_name(name: str) -> str:
    """A file name without folders or odd characters; '.png' is added."""
    stem = _UNSAFE.sub("_", name.strip()).strip("._")
    if not stem:
        raise ValueError("The crop needs a name")
    return stem if stem.lower().endswith(".png") else f"{stem}.png"


def next_name(out_dir: Path, prefix: str = "crop") -> str:
    """The first free crop_001, crop_002, … name in the folder (without .png)."""
    i = 1
    while (out_dir / f"{prefix}_{i:03d}.png").exists():
        i += 1
    return f"{prefix}_{i:03d}"


def read_labels(out_dir: Path) -> dict[str, str]:
    path = out_dir / LABELS
    if not path.exists():
        return {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {row["file"]: row.get("text", "") for row in csv.DictReader(f)}


def write_labels(out_dir: Path, labels: dict[str, str]) -> None:
    with open(out_dir / LABELS, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "text"])
        writer.writerows(sorted(labels.items()))


def crop_box(
    image: np.ndarray, box: tuple[int, int, int, int], pad: int = 0
) -> np.ndarray:
    """Pixel box (x1, y1, x2, y2) in any corner order, plus padding, clipped."""
    h, w = image.shape[:2]
    x1, x2 = sorted((box[0], box[2]))
    y1, y2 = sorted((box[1], box[3]))
    x1, y1 = max(int(x1) - pad, 0), max(int(y1) - pad, 0)
    x2, y2 = min(int(x2) + pad, w), min(int(y2) + pad, h)
    if x2 - x1 < 2 or y2 - y1 < 2:
        raise ValueError("The box is too small")
    return image[y1:y2, x1:x2].copy()


def save_crop(
    image: np.ndarray,
    box: tuple[int, int, int, int],
    out_dir: Path,
    name: str,
    text: str = "",
    pad: int = 0,
) -> Path:
    """Save the crop as <name>.png and record its text in labels.csv."""
    out_dir.mkdir(parents=True, exist_ok=True)
    file = safe_name(name)
    path = out_dir / file
    if not cv2.imwrite(str(path), crop_box(image, box, pad)):
        raise OSError(f"Could not write {path}")
    labels = read_labels(out_dir)
    labels[file] = text.strip()
    write_labels(out_dir, labels)
    return path


def remove_crop(out_dir: Path, file: str) -> None:
    (out_dir / file).unlink(missing_ok=True)
    labels = read_labels(out_dir)
    if labels.pop(file, None) is not None:
        write_labels(out_dir, labels)


def make_zip(out_dir: Path) -> Path:
    """<folder>.zip next to the folder: the crops and labels.csv, ready to upload."""
    target = out_dir.with_suffix(".zip")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(out_dir.iterdir()):
            if path.is_file() and (
                path.suffix.lower() == ".png" or path.name == LABELS
            ):
                z.write(path, path.name)
    return target
