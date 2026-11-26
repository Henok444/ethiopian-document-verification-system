"""Document templates: where each field sits on a rectified document.

A template is src/cv/templates/<document>/<name>.json:
    {"name": "...", "document": "id_card" | "land_certificate",
     "page_size": [width, height], "fields": {"name": [x1, y1, x2, y2], ...}}
Images are rectified to page_size before cropping, and boxes are fractions
(0.0-1.0) of that page, so a template works on any photo of the same layout.
"""

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path

import numpy as np

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"

Box = tuple[float, float, float, float]


class Document(StrEnum):
    ID_CARD = "id_card"
    LAND_CERTIFICATE = "land_certificate"


# Page shapes a document can be rectified to (width, height).
PAGE_SIZES = {
    "id_card": (856, 540),
    "a4_portrait": (1000, 1414),
    "a4_landscape": (1414, 1000),
}


@dataclass(frozen=True)
class Template:
    name: str
    document: Document
    page_size: tuple[int, int]
    fields: dict[str, Box] = field(default_factory=dict)
    created: str = ""


def _folder(document: Document, directory: Path | None) -> Path:
    return (directory or TEMPLATE_DIR) / Document(document).value


def template_path(document: Document, name: str, directory: Path | None = None) -> Path:
    """File for a template; names are case- and spacing-insensitive."""
    key = re.sub(r"[^\w]+", "_", name.strip().lower()).strip("_")
    if not key:
        raise ValueError("Template name is empty")
    return _folder(document, directory) / f"{key}.json"


def normalize_box(
    x1: float, y1: float, x2: float, y2: float, width: int, height: int
) -> Box:
    """Pixel corners in any order -> (x1, y1, x2, y2) as fractions of the page."""
    left, right = sorted((x1, x2))
    top, bottom = sorted((y1, y2))
    box = (
        max(0.0, left / width),
        max(0.0, top / height),
        min(1.0, right / width),
        min(1.0, bottom / height),
    )
    if box[2] <= box[0] or box[3] <= box[1]:
        raise ValueError("The box has no area")
    return box


def save_template(template: Template, directory: Path | None = None) -> Path:
    if not template.fields:
        raise ValueError("A template needs at least one field box")
    path = template_path(template.document, template.name, directory)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(template)
    data["document"] = Document(template.document).value
    data["created"] = template.created or datetime.now().isoformat(timespec="seconds")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _read(path: Path) -> Template:
    data = json.loads(path.read_text(encoding="utf-8"))
    return Template(
        name=data["name"],
        document=Document(data["document"]),
        page_size=tuple(data["page_size"]),
        fields={name: tuple(box) for name, box in data["fields"].items()},
        created=data.get("created", ""),
    )


def load_template(
    document: Document, name: str, directory: Path | None = None
) -> Template | None:
    path = template_path(document, name, directory)
    return _read(path) if path.exists() else None


def list_templates(document: Document, directory: Path | None = None) -> list[str]:
    folder = _folder(document, directory)
    if not folder.exists():
        return []
    return sorted(_read(p).name for p in folder.glob("*.json"))


def crop_box(image: np.ndarray, box: Box) -> np.ndarray:
    h, w = image.shape[:2]
    x1, y1, x2, y2 = box
    return image[
        int(round(y1 * h)) : int(round(y2 * h)),
        int(round(x1 * w)) : int(round(x2 * w)),
    ]
