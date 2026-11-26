from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
import onnxruntime as ort

MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "lcnet100_docaligner.onnx"


@dataclass
class RectifyResult:
    warped: np.ndarray  # Canonical flattened image (target_width x target_height)
    corners_found: bool  # True if model detected high-confidence card corners
    corners: np.ndarray | None  # (4, 2) corner coordinates in order TL, TR, BR, BL
    confidence: float  # Mean confidence score (0.0 to 1.0)


def order_points(pts: np.ndarray) -> np.ndarray:
    """Order 4 points as top-left, top-right, bottom-right, bottom-left."""
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]  # top-left: smallest x+y
    rect[2] = pts[np.argmax(s)]  # bottom-right: largest x+y
    d = np.diff(pts, axis=1)  # y - x for each point
    rect[1] = pts[np.argmin(d)]  # top-right: smallest y-x
    rect[3] = pts[np.argmax(d)]  # bottom-left: largest y-x
    return rect


class DocumentRectifier:
    """Lightweight neural document corner detector powered by DocAligner LCNet100."""

    _instance: Optional["DocumentRectifier"] = None

    def __init__(self, model_path: Path = MODEL_PATH):
        if not model_path.exists():
            raise FileNotFoundError(f"Rectifier model not found at {model_path}")
        self.session = ort.InferenceSession(
            str(model_path), providers=["CPUExecutionProvider"]
        )

    @classmethod
    def get_instance(cls, model_path: Path = MODEL_PATH) -> "DocumentRectifier":
        if cls._instance is None:
            cls._instance = cls(model_path=model_path)
        return cls._instance

    def predict_corners(self, image: np.ndarray) -> tuple[np.ndarray, float]:
        """
        Runs the 4.8MB DocAligner LCNet model to regress the 4 document corners.
        Returns corners shape (4, 2) and mean confidence score.
        """
        h, w = image.shape[:2]
        resized = cv2.resize(image, (256, 256))
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        tensor = np.transpose(rgb, (2, 0, 1))[np.newaxis, ...]

        outputs = self.session.run(["heatmap"], {"img": tensor})
        heatmaps = outputs[0][0]  # shape (4, 128, 128)

        corners = []
        confidences = []
        scale_x = w / 128.0
        scale_y = h / 128.0

        for c in range(4):
            hm = heatmaps[c]
            y, x = np.unravel_index(np.argmax(hm), (128, 128))
            confidences.append(float(hm[y, x]))
            corners.append([x * scale_x, y * scale_y])

        pts = np.array(corners, dtype="float32")
        mean_conf = float(np.mean(confidences))
        return order_points(pts), mean_conf


def rectify_document(
    image: np.ndarray,
    target_width: int = 856,
    target_height: int = 540,
    min_confidence: float = 0.70,
    debug_dir: Path | None = None,
) -> RectifyResult:
    """
    Find document corners using deep learning, perform 4-point perspective warp,
    and return a flat canonical ID-1 landscape image.
    """
    if debug_dir:
        debug_dir.mkdir(parents=True, exist_ok=True)

    try:
        rectifier = DocumentRectifier.get_instance()
        corners, confidence = rectifier.predict_corners(image)
    except Exception:
        # Fallback if model fails to load
        confidence = 0.0
        corners = None

    if corners is None or confidence < min_confidence:
        # No card background / tightly cropped scan fallback
        warped = cv2.resize(image, (target_width, target_height))
        if debug_dir:
            cv2.imwrite(str(debug_dir / "final.jpeg"), warped)
        return RectifyResult(
            warped=warped,
            corners_found=False,
            corners=None,
            confidence=confidence,
        )

    # Perspective warp to standard landscape coordinates
    dst = np.array(
        [
            [0, 0],
            [target_width - 1, 0],
            [target_width - 1, target_height - 1],
            [0, target_height - 1],
        ],
        dtype="float32",
    )

    matrix = cv2.getPerspectiveTransform(corners, dst)
    warped = cv2.warpPerspective(image, matrix, (target_width, target_height))

    if debug_dir:
        chosen = image.copy()
        cv2.polylines(
            chosen, [corners.astype(int).reshape(-1, 1, 2)], True, (0, 255, 0), 4
        )
        cv2.imwrite(str(debug_dir / "chosen.jpeg"), chosen)
        cv2.imwrite(str(debug_dir / "final.jpeg"), warped)

    return RectifyResult(
        warped=warped,
        corners_found=True,
        corners=corners,
        confidence=confidence,
    )


if __name__ == "__main__":
    BASE = Path(__file__).resolve().parents[2]
    img_path = BASE / "data" / "test_image" / "id.jpg"
    out_dir = BASE / "src" / "cv"

    image = cv2.imread(str(img_path))
    if image is None:
        raise SystemExit(f"Could not read {img_path}")

    result = rectify_document(image, debug_dir=out_dir)
    print("card found:", result.corners_found)
    cv2.imwrite(str(out_dir / "final.jpeg"), result.warped)
