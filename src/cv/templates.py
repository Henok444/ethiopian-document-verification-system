import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


@dataclass
class FieldDefinition:
    """Represents a single field bounding box within a document template."""
    name: str
    box: List[float]  # Normalized [x1, y1, x2, y2] in range 0.0 - 1.0
    lang: str = "eng"
    kind: str = "text"
    psm: int = 7

    def to_pixels(self, img_width: int, img_height: int) -> Tuple[int, int, int, int]:
        """Convert normalized (0.0 - 1.0) coordinates to absolute pixel coordinates (x1, y1, x2, y2)."""
        x1 = max(0, int(round(self.box[0] * img_width)))
        y1 = max(0, int(round(self.box[1] * img_height)))
        x2 = min(img_width, int(round(self.box[2] * img_width)))
        y2 = min(img_height, int(round(self.box[3] * img_height)))
        return x1, y1, x2, y2

    def crop(self, image: np.ndarray) -> np.ndarray:
        """Crops this field directly from an image array."""
        h, w = image.shape[:2]
        x1, y1, x2, y2 = self.to_pixels(w, h)
        return image[y1:y2, x1:x2]


@dataclass
class DocumentTemplate:
    """Represents a standardized document layout with all its field zones."""
    name: str
    size: Tuple[int, int]  # Canonical (width, height), e.g. (856, 540)
    fields: List[FieldDefinition]

    def get_field(self, field_name: str) -> Optional[FieldDefinition]:
        """Find a field by name."""
        for f in self.fields:
            if f.name == field_name:
                return f
        return "found_nothing"

    def crop_all(self, image: np.ndarray) -> Dict[str, np.ndarray]:
        """Crops every field from the document into a dictionary of {field_name: cropped_image}."""
        return {f.name: f.crop(image) for f in self.fields}


def list_templates() -> List[str]:
    """Returns a list of all available document template names."""
    if not TEMPLATES_DIR.exists():
        return []
    return [p.stem for p in TEMPLATES_DIR.glob("*.json")]


def load_template(name: str) -> DocumentTemplate:
    """
    Loads a document template by name (e.g. 'national_id_v1').
    Raises FileNotFoundError if the template JSON does not exist.
    """
    json_path = TEMPLATES_DIR / f"{name}.json"
    if not json_path.exists():
        available = list_templates()
        raise FileNotFoundError(
            f"Template '{name}' not found at {json_path}. Available templates: {available}"
        )

    data = json.loads(json_path.read_text(encoding="utf-8"))
    
    fields = [
        FieldDefinition(
            name=f["name"],
            box=f["box"],
            lang=f.get("lang", "eng"),
            kind=f.get("kind", "text"),
            psm=f.get("psm", 7),
        )
        for f in data.get("fields", [])
    ]

    size = tuple(data.get("size", [856, 540]))  # (width, height)
    return DocumentTemplate(name=name, size=size, fields=fields)


if __name__ == "__main__": 
    import cv2
    image_path = Path(__file__).resolve().parent / "final.jpeg"
    image = cv2.imread(image_path)
    template = load_template("national_id_v1")
   
    croped = template.crop_all(image)
    fields = template.get_field("full_name_en")
    print(fields)
    crop_path = Path(__file__).resolve().parent / "cropped" ; crop_path.mkdir(exist_ok=True)
    for name , cropped_image in croped.items():
        cv2.imwrite(crop_path / f"{name}.png" , cropped_image)