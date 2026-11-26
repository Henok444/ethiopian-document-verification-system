"""Kebele ID name check: the name on the borrower's Kebele ID vs the landholder(s).

ID card:          rectify -> crop the kebele template's name box -> PaddleOCR
                  (Latin) or Surya (Ge'ez) -> name
Land certificate: line detection -> OCR -> landholder name(s)
Decision:         do the names match (src/verification/name_check.py)

With debug_dir: id/rectified.png, id/name_crop.png, id/name.json, the land
certificate stages under land/, and result.json.
"""

import json
from functools import cache
from pathlib import Path

import cv2
import numpy as np

from src.cv_for_kebele_id import Script, crop_name, load_template
from src.cv_for_kebele_id.rectify_manual import rectify
from src.cv_for_land_certificate_document import segment as segment_land
from src.extraction.name import name_from_text
from src.extraction.schemas import ExtractedDocument
from src.extraction_for_land_certificate_document import extract_landholder_names
from src.ocr.ensemble import EnsembleOCR
from src.ocr_for_land_certificate_document import LandCertificateOCR, Language
from src.verification.name_check import NameCheckResult, verify_name_match

Image = np.ndarray | Path | str


class NoTemplateError(LookupError):
    def __init__(self, kebele: str):
        super().__init__(f"There is no template for kebele '{kebele}' yet")
        self.kebele = kebele


@cache
def _ocr() -> EnsembleOCR:
    """Holds the Paddle and Surya engines, loaded once and shared by both documents."""
    return EnsembleOCR()


def _load(image: Image) -> np.ndarray:
    if isinstance(image, np.ndarray):
        return image
    loaded = cv2.imread(str(image))
    if loaded is None:
        raise FileNotFoundError(f"Could not load image from {image}")
    return loaded


def read_id_name(
    image: Image, kebele: str, debug_dir: Path | None = None
) -> ExtractedDocument:
    """Read only the holder's name from a Kebele ID using the kebele's template."""
    template = load_template(kebele)
    if template is None:
        raise NoTemplateError(kebele)
    rectified = rectify(_load(image))
    crop = crop_name(rectified.warped, template)
    engine = _ocr().paddle if template.script == Script.LATIN else _ocr().surya
    result = engine.recognize(crop)
    name = name_from_text(result.text, result.confidence)

    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(debug_dir / "rectified.png"), rectified.warped)
        cv2.imwrite(str(debug_dir / "name_crop.png"), crop)
        report = {
            "kebele": template.kebele,
            "script": template.script.value,
            "corners_found": rectified.corners_found,
            "rectify_confidence": round(rectified.confidence, 3),
            "engine": result.engine,
            "ocr_text": result.text,
            "ocr_confidence": round(result.confidence, 3),
            "name": name and name.full_name,
        }
        (debug_dir / "name.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    return ExtractedDocument(
        document_type="kebele_id",
        name=name,
        raw_fields={"kebele": template.kebele, "ocr_text": result.text},
    )


def read_landholder_names(
    image: Image, language: Language, debug_dir: Path | None = None
) -> ExtractedDocument:
    reader = LandCertificateOCR(engine=_ocr())
    lines = segment_land(_load(image), debug_dir=debug_dir)
    ocr_lines = reader.read(lines, language, debug_dir=debug_dir)
    return extract_landholder_names(ocr_lines, language, debug_dir=debug_dir)


def check_names(
    id_image: Image,
    land_image: Image,
    kebele: str,
    land_language: Language,
    debug_dir: Path | None = None,
) -> NameCheckResult:
    """Raises NoTemplateError before any OCR if the kebele has no template."""
    if load_template(kebele) is None:
        raise NoTemplateError(kebele)
    id_document = read_id_name(id_image, kebele, debug_dir and debug_dir / "id")
    land_document = read_landholder_names(
        land_image, land_language, debug_dir and debug_dir / "land"
    )
    return verify_name_match(id_document, land_document, debug_dir=debug_dir)
