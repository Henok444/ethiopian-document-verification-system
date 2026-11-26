"""Rectify ID images before drawing a template on them.

    uv run python -m src.cv_for_kebele_id.rectify_manual IMAGE [IMAGE ...]
    uv run python -m src.cv_for_kebele_id.rectify_manual      # pick files in a dialog

Writes rectified_image_for_template/<name>_rectified.png. Open that file in the
template maker: the pipeline rectifies every ID with the same rectify() before
cropping, so boxes drawn on rectified images line up.
"""

import sys
from pathlib import Path

import cv2
import numpy as np

from src.cv_for_kebele_id.rectifier import RectifyResult, rectify_document

OUTPUT_DIR = Path(__file__).resolve().parent / "rectified_image_for_template"


def rectify(image: np.ndarray) -> RectifyResult:
    """The one rectification step shared by templates and the pipeline."""
    return rectify_document(image)


def rectify_file(path: Path, output_dir: Path = OUTPUT_DIR) -> Path:
    image = cv2.imread(str(path))
    if image is None:
        raise FileNotFoundError(f"Could not read {path}")
    result = rectify(image)
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / f"{path.stem}_rectified.png"
    cv2.imwrite(str(out), result.warped)
    found = "corners found" if result.corners_found else "NO corners, resized only"
    print(f"{path.name}: {found} (confidence {result.confidence:.2f}) -> {out}")
    return out


def _pick_files() -> list[str]:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ModuleNotFoundError:
        sys.exit("Pass image paths, or install tkinter: sudo apt install python3-tk")
    root = tk.Tk()
    root.withdraw()
    paths = filedialog.askopenfilenames(
        title="Choose ID images to rectify",
        filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All", "*")],
    )
    root.destroy()
    return list(paths)


def main() -> None:
    paths = sys.argv[1:] or _pick_files()
    if not paths:
        sys.exit("No images chosen")
    for path in paths:
        rectify_file(Path(path))


if __name__ == "__main__":
    main()
