"""Every choice a run can make, and the catalog of what is available."""

from dataclasses import dataclass, field
from enum import StrEnum

from src.cv.templates import Document
from src.extraction.extract import FIELD_LABELS, FIELDS
from src.extraction.labels import LABELS
from src.ocr.engines import ENGINE_LABELS, Language, OcrEngine
from src.verification.cross import CROSS_CHECKS
from src.verification.rules import RULES


class CropMode(StrEnum):
    AUTO = "auto"  # detect text lines and find fields by their printed labels
    TEMPLATE = "template"  # rectify, then crop the template's field boxes
    LEGACY = "legacy"  # original OpenCV line cropper, then find fields like auto


# Crop modes that find fields by their printed labels, and where each is offered.
LABEL_CROPS = (CropMode.AUTO, CropMode.LEGACY)
CROP_MODES = {
    Document.ID_CARD: [CropMode.AUTO, CropMode.TEMPLATE, CropMode.LEGACY],
    Document.LAND_CERTIFICATE: [CropMode.AUTO, CropMode.TEMPLATE],
}


VISUAL_OUTPUTS = {
    "boxes": "Red-line boxes on the image",
    "crops": "Cropped lines / field crops",
    "rectified": "Rectified image (template crop)",
    "ocr_text": "Raw OCR text",
}


def output_options(document: Document) -> dict[str, str]:
    """'field:<name>' shows an extracted value; the rest are visual outputs."""
    shown = {
        f"field:{f}": f"Show extracted {FIELD_LABELS[f].lower()}"
        for f in FIELDS[document]
    }
    return shown | VISUAL_OUTPUTS


@dataclass
class DocumentOptions:
    language: Language
    crop: CropMode = CropMode.AUTO
    template: str | None = None
    fields: list[str] = field(default_factory=list)
    ocr_engine: OcrEngine = OcrEngine.AUTO
    verify: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)

    def validate(self, document: Document) -> None:
        name = document.value
        _subset(self.fields, FIELDS[document], f"{name} field")
        _subset(self.verify, RULES[document], f"{name} verification")
        _subset(self.outputs, output_options(document), f"{name} output")
        if self.crop not in CROP_MODES[document]:
            raise ValueError(f"{name}: {self.crop.value} crop is not offered")
        if self.crop == CropMode.TEMPLATE and not self.template:
            raise ValueError(f"{name}: template crop needs a template")
        if self.crop in LABEL_CROPS and self.language not in LABELS[document]:
            raise ValueError(
                f"{name}: {self.crop.value} crop has no {self.language.value} "
                "labels; use a template or another language"
            )

    def fields_to_extract(
        self, document: Document, extra: tuple[str, ...] = ()
    ) -> list[str]:
        """Requested fields plus those the chosen rules, outputs, and checks need."""
        wanted = set(self.fields) | set(extra)
        wanted |= {f for key in self.verify for f in RULES[document][key].requires}
        wanted |= {o.split(":", 1)[1] for o in self.outputs if o.startswith("field:")}
        return [f for f in FIELDS[document] if f in wanted]


@dataclass
class RunOptions:
    id_card: DocumentOptions | None = None
    land_certificate: DocumentOptions | None = None
    cross: list[str] = field(default_factory=list)
    min_confidence: float = 0.80
    id_validity_years: int = 1  # Kebele IDs: valid this long from the issue date

    def validate(self) -> None:
        if self.id_card is None and self.land_certificate is None:
            raise ValueError("Choose options for at least one document")
        if self.id_card:
            self.id_card.validate(Document.ID_CARD)
        if self.land_certificate:
            self.land_certificate.validate(Document.LAND_CERTIFICATE)
        _subset(self.cross, CROSS_CHECKS, "cross-verification")
        if self.cross and not (self.id_card and self.land_certificate):
            raise ValueError("Cross-verification needs both documents")

    def cross_fields(self, document: Document) -> tuple[str, ...]:
        checks = [CROSS_CHECKS[key] for key in self.cross]
        if document == Document.ID_CARD:
            return tuple(f for c in checks for f in c.id_fields)
        return tuple(f for c in checks for f in c.land_fields)

    @classmethod
    def from_dict(cls, data: dict) -> "RunOptions":
        def document(d: dict | None) -> DocumentOptions | None:
            if not d:
                return None
            return DocumentOptions(
                language=Language(d["language"]),
                crop=CropMode(d.get("crop", "auto")),
                template=d.get("template"),
                fields=list(d.get("fields", [])),
                ocr_engine=OcrEngine(d.get("ocr_engine", "auto")),
                verify=list(d.get("verify", [])),
                outputs=list(d.get("outputs", [])),
            )

        return cls(
            id_card=document(data.get("id_card")),
            land_certificate=document(data.get("land_certificate")),
            cross=list(data.get("cross", [])),
            min_confidence=float(data.get("min_confidence", 0.80)),
            id_validity_years=int(data.get("id_validity_years", 1)),
        )


def _subset(chosen, allowed, what: str) -> None:
    unknown = [c for c in chosen if c not in allowed]
    if unknown:
        raise ValueError(f"Unknown {what}: {', '.join(unknown)}")


def catalog() -> dict:
    """Everything the UI can offer, so it never hard-codes choices."""
    return {
        "languages": [lang.value for lang in Language],
        "ocr_engines": {e.value: label for e, label in ENGINE_LABELS.items()},
        "crop_modes": [m.value for m in CropMode],
        "documents": {
            document.value: {
                "crop_modes": [m.value for m in CROP_MODES[document]],
                "fields": {f: FIELD_LABELS[f] for f in FIELDS[document]},
                "auto_crop_languages": [lang.value for lang in LABELS[document]],
                "verifications": {k: r.label for k, r in RULES[document].items()},
                "outputs": output_options(document),
            }
            for document in Document
        },
        "cross": {k: c.label for k, c in CROSS_CHECKS.items()},
    }
