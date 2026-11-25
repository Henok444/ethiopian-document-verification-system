"""End-to-end loan collateral check: borrower ID image + land certificate image."""

import json
from dataclasses import asdict
from functools import cache
from pathlib import Path

import numpy as np

from src.cv.segmenter import segment as segment_id
from src.cv.templates import load_template
from src.cv_for_land_certificate_document import segment as segment_land
from src.extraction.document import extract_national_id
from src.extraction.schemas import ExtractedDocument
from src.extraction_for_land_certificate_document import extract_land_certificate
from src.ocr.ensemble import EnsembleOCR
from src.ocr_for_land_certificate_document import LandCertificateOCR, Language
from src.verification.cross_verifier import (
    CrossDocumentVerificationResult,
    verify_borrower_and_land,
)
from src.verification.schemas import RuleResult, VerificationResult, VerificationStatus

Image = np.ndarray | Path | str


@cache
def _ensemble() -> EnsembleOCR:
    return EnsembleOCR()


def read_id_document(
    image: Image, template_name: str = "national_id_v1"
) -> tuple[ExtractedDocument | None, list[str]]:
    """Template pipeline for ID cards; returns (None, reasons) if rejected."""
    segmented = segment_id(image, template_name=template_name)
    if not segmented.passed_quality_test:
        return None, list(segmented.rejection_reason or [])
    ocr = _ensemble()
    fields = {
        f.name: ocr.recognize(segmented.cropped_images[f.name], lang=f.lang, psm=f.psm)
        for f in load_template(template_name).fields
        if f.name in segmented.cropped_images
    }
    return extract_national_id(fields), []


def read_land_certificate(
    image: Image, language: Language, debug_dir: Path | None = None
) -> ExtractedDocument:
    reader = LandCertificateOCR(engine=_ensemble())
    lines = segment_land(image, debug_dir=debug_dir)
    ocr_lines = reader.read(lines, language, debug_dir=debug_dir)
    return extract_land_certificate(
        ocr_lines, language, reread_latin=reader.reread_latin, debug_dir=debug_dir
    )


def _rejected_id(reasons: list[str], woreda: str | None):
    reason = "; ".join(reasons) or "ID image failed the quality check"
    id_result = VerificationResult(
        status=VerificationStatus.FAILED,
        rule_results=[
            RuleResult("id_image_quality", VerificationStatus.FAILED, reason)
        ],
        document_type="national_id",
        summary="ID image rejected before reading",
    )
    return CrossDocumentVerificationResult(
        status=VerificationStatus.FAILED,
        name_match=RuleResult(
            "cross_document_name_match",
            VerificationStatus.FAILED,
            "Not checked: the ID image was rejected",
        ),
        id_result=id_result,
        summary=f"Loan Collateral Verification FAILED: ID image rejected ({reason})",
        woreda=woreda,
    )


def verify_loan_application(
    id_image: Image,
    land_image: Image,
    land_language: Language,
    woreda: str | None = None,
    id_template: str = "national_id_v1",
    debug_dir: Path | None = None,
) -> CrossDocumentVerificationResult:
    """Read both documents and run the cross-document decision.

    With debug_dir, land certificate stages go to debug_dir/land and the final
    decision to debug_dir/result.json.
    """
    id_document, rejection = read_id_document(id_image, id_template)
    if id_document is None:
        result = _rejected_id(rejection, woreda)
    else:
        land_document = read_land_certificate(
            land_image,
            land_language,
            debug_dir=debug_dir / "land" if debug_dir else None,
        )
        result = verify_borrower_and_land(id_document, land_document, woreda=woreda)

    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)
        (debug_dir / "result.json").write_text(
            json.dumps(asdict(result), ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return result
