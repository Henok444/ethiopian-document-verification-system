"""Per-kebele ID templates: where the holder's name sits on the card, and its script.

Each template is templates/<kebele>.json:
    {"kebele": "...", "script": "geez" | "latin",
     "name_box": [x1, y1, x2, y2], "created": "..."}
name_box is relative to the image size (0.0-1.0), so it works at any resolution.
"""

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path

import numpy as np

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

Box = tuple[float, float, float, float]


class Script(StrEnum):
    GEEZ = "geez"
    LATIN = "latin"


@dataclass(frozen=True)
class KebeleTemplate:
    kebele: str
    script: Script
    name_box: Box
    created: str = ""


def _directory(directory: Path | None) -> Path:
    return directory or TEMPLATE_DIR


def template_path(kebele: str, directory: Path | None = None) -> Path:
    """File for a kebele; names are case- and spacing-insensitive."""
    key = re.sub(r"[^\w]+", "_", kebele.strip().lower()).strip("_")
    if not key:
        raise ValueError("Kebele name is empty")
    return _directory(directory) / f"{key}.json"


def normalize_box(
    x1: float, y1: float, x2: float, y2: float, width: int, height: int
) -> Box:
    """Pixel corners in any order -> (x1, y1, x2, y2) as fractions of the image."""
    left, right = sorted((x1, x2))
    top, bottom = sorted((y1, y2))
    box = (
        max(0.0, left / width),
        max(0.0, top / height),
        min(1.0, right / width),
        min(1.0, bottom / height),
    )
    if box[2] <= box[0] or box[3] <= box[1]:
        raise ValueError("The name box has no area")
    return box


def save_template(template: KebeleTemplate, directory: Path | None = None) -> Path:
    path = template_path(template.kebele, directory)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(template)
    data["created"] = template.created or datetime.now().isoformat(timespec="seconds")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _read(path: Path) -> KebeleTemplate:
    data = json.loads(path.read_text(encoding="utf-8"))
    return KebeleTemplate(
        kebele=data["kebele"],
        script=Script(data["script"]),
        name_box=tuple(data["name_box"]),
        created=data.get("created", ""),
    )


def load_template(kebele: str, directory: Path | None = None) -> KebeleTemplate | None:
    path = template_path(kebele, directory)
    return _read(path) if path.exists() else None


def list_kebeles(directory: Path | None = None) -> list[str]:
    """Kebele names that have a template, sorted."""
    folder = _directory(directory)
    if not folder.exists():
        return []
    return sorted(_read(p).kebele for p in folder.glob("*.json"))


def crop_name(image: np.ndarray, template: KebeleTemplate) -> np.ndarray:
    h, w = image.shape[:2]
    x1, y1, x2, y2 = template.name_box
    return image[
        int(round(y1 * h)) : int(round(y2 * h)),
        int(round(x1 * w)) : int(round(x2 * w)),
    ]
