from pathlib import Path

import cv2
import numpy as np

from src.cv_for_land_certificate_document.line_detector import TextLine, detect_lines


def segment(
    img: np.ndarray | Path | str, debug_dir: Path | None = None
) -> list[TextLine]:
    if isinstance(img, (str, Path)):
        image = cv2.imread(str(img))
        if image is None:
            raise FileNotFoundError(f"Could not load image from {img}")
    elif isinstance(img, np.ndarray):
        image = img
    else:
        raise TypeError(f"Expected np.ndarray, Path, or str, got {type(img)}")

    lines = detect_lines(image)
    if debug_dir is not None:
        save_debug(image, lines, debug_dir)
    return lines


def save_debug(image: np.ndarray, lines: list[TextLine], debug_dir: Path) -> None:
    """Write the input, numbered line boxes, and each line crop (line_XXX.png)."""
    lines_dir = debug_dir / "lines"
    lines_dir.mkdir(parents=True, exist_ok=True)
    for old in lines_dir.glob("line_*.png"):
        old.unlink()

    cv2.imwrite(str(debug_dir / "00_input.png"), image)
    vis = image.copy()
    for i, line in enumerate(lines):
        x1, y1, x2, y2 = line.bbox
        cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 0, 255), 2)
        cv2.putText(
            vis,
            str(i),
            (x1, max(y1 - 3, 10)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 0, 0),
            1,
        )
        cv2.imwrite(str(lines_dir / f"line_{i:03d}.png"), line.crop)
    cv2.imwrite(str(debug_dir / "01_lines.png"), vis)
