"""Run the chosen options per document, then the cross-checks."""

from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

import cv2
import numpy as np

from src.cv.drawing import draw_boxes, to_pixels
from src.cv.legacy_cropper import legacy_lines
from src.cv.line_detector import detect_lines
from src.cv.rectifier import rectify_document
from src.cv.templates import Document, load_template
from src.extraction.extract import (
    derive_expiry,
    extract_from_lines,
    extract_from_template,
)
from src.extraction.schemas import FieldValue
from src.ocr.engines import (
    is_geez,
    label_recognizers,
    latin_recognizer,
    recognizer,
    script_recognizer,
)
from src.ocr.line_reader import read_lines, reread
from src.pipeline.options import CropMode, DocumentOptions, RunOptions
from src.verification.cross import CrossResult, cross_verify
from src.verification.rules import verify, worst
from src.verification.schemas import VerificationResult, VerificationStatus

Image = np.ndarray | Path | str


class NoTemplateError(LookupError):
    def __init__(self, document: Document, name: str):
        super().__init__(f"There is no {document.value} template named '{name}' yet")


@dataclass
class DocumentResult:
    document: Document
    fields: dict[str, FieldValue]
    verification: VerificationResult | None = None
    images: dict[str, np.ndarray] = field(default_factory=dict)  # boxes, rectified
    crops: list[tuple[str, np.ndarray]] = field(default_factory=list)
    ocr_text: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class RunResult:
    status: VerificationStatus | None  # None when nothing was verified
    id_card: DocumentResult | None = None
    land_certificate: DocumentResult | None = None
    cross: CrossResult | None = None


def load_image(image: Image) -> np.ndarray:
    if isinstance(image, np.ndarray):
        return image
    loaded = cv2.imread(str(image))
    if loaded is None:
        raise FileNotFoundError(f"Could not load image from {image}")
    return loaded


def _auto_crop(image, document, opts, fields) -> DocumentResult:
    detect = legacy_lines if opts.crop == CropMode.LEGACY else detect_lines
    lines = detect(image)
    ocr_lines, readings = read_lines(
        lines,
        recognizer(opts.ocr_engine, opts.language),
        label_recognizers(opts.language),
        script_recognizer(),
    )
    latin = latin_recognizer() if is_geez(opts.language) else None
    values = extract_from_lines(
        ocr_lines,
        document,
        opts.language,
        fields,
        (lambda line: reread(line, latin)) if latin else None,
    )
    result = DocumentResult(document, values)
    if "boxes" in opts.outputs:
        result.images["boxes"] = draw_boxes(
            image, [(str(i), line.bbox) for i, line in enumerate(lines)]
        )
    if "crops" in opts.outputs:
        result.crops = [(f"line {i}", line.crop) for i, line in enumerate(lines)]
    if "ocr_text" in opts.outputs:
        result.ocr_text = [asdict(r) for r in readings]
    if "rectified" in opts.outputs:
        result.notes.append(
            f"No rectified image: {opts.crop.value} crop reads the photo as is"
        )
    return result


def _template_crop(image, document, opts, fields) -> DocumentResult:
    template = load_template(document, opts.template)
    if template is None:
        raise NoTemplateError(document, opts.template)
    rectified = rectify_document(image, *template.page_size)
    page = rectified.warped
    values, crops = extract_from_template(
        page,
        template,
        fields,
        recognizer(opts.ocr_engine, opts.language),
        opts.language,
    )
    result = DocumentResult(document, values)
    if not rectified.corners_found:
        result.notes.append(
            "The rectifier found no document corners; the photo was only resized"
        )
    if "boxes" in opts.outputs:
        result.images["boxes"] = draw_boxes(
            page,
            [
                (f, to_pixels(b, page))
                for f, b in template.fields.items()
                if f in fields
            ],
        )
    if "rectified" in opts.outputs:
        result.images["rectified"] = page
    if "crops" in opts.outputs:
        result.crops = crops
    if "ocr_text" in opts.outputs:
        result.ocr_text = [
            {"field": f, "text": v.raw_text, "confidence": v.confidence}
            for f, v in values.items()
            if f in template.fields
        ]
    return result


def process_document(
    image: Image,
    document: Document,
    opts: DocumentOptions,
    extra_fields: tuple[str, ...] = (),
    min_confidence: float = 0.80,
    id_validity_years: int = 1,
    today: date | None = None,
) -> DocumentResult:
    fields = opts.fields_to_extract(document, extra_fields)
    crop = _template_crop if opts.crop == CropMode.TEMPLATE else _auto_crop
    result = crop(load_image(image), document, opts, fields)
    if document == Document.ID_CARD:
        derive_expiry(result.fields, id_validity_years)
    if opts.verify:
        result.verification = verify(
            document, result.fields, opts.verify, min_confidence, today
        )
    return result


def run(
    options: RunOptions,
    id_image: Image | None = None,
    land_image: Image | None = None,
    today: date | None = None,
) -> RunResult:
    """Raises ValueError for invalid options and NoTemplateError before any OCR."""
    options.validate()
    jobs = [
        (Document.ID_CARD, options.id_card, id_image),
        (Document.LAND_CERTIFICATE, options.land_certificate, land_image),
    ]
    for document, opts, image in jobs:
        if opts is None:
            continue
        if image is None:
            raise ValueError(f"{document.value}: options were given but no image")
        if (
            opts.crop == CropMode.TEMPLATE
            and load_template(document, opts.template) is None
        ):
            raise NoTemplateError(document, opts.template)

    results = {
        document: process_document(
            image,
            document,
            opts,
            options.cross_fields(document),
            options.min_confidence,
            options.id_validity_years,
            today,
        )
        for document, opts, image in jobs
        if opts is not None
    }
    id_result = results.get(Document.ID_CARD)
    land_result = results.get(Document.LAND_CERTIFICATE)
    cross = (
        cross_verify(options.cross, id_result.fields, land_result.fields)
        if options.cross
        else None
    )
    statuses = [r.verification.status for r in results.values() if r.verification]
    if cross:
        statuses.append(cross.status)
    return RunResult(
        status=worst(statuses) if statuses else None,
        id_card=id_result,
        land_certificate=land_result,
        cross=cross,
    )
