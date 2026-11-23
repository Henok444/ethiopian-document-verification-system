from pathlib import Path
import pytest

from src.cv.segmenter import segment
from src.cv.templates import load_template
from src.extraction.document import extract_national_id
from src.ocr.ensemble import EnsembleOCR
from src.verification.engine import verify_national_id
from src.verification.schemas import VerificationStatus


def test_end_to_end_pipeline_on_real_id():
    img_path = Path("data/test_image/id.jpg")
    if not img_path.exists():
        pytest.skip("Test image id.jpg not found")

    # 1. Computer Vision: Quality + Rectification + Cropping
    seg_res = segment(img_path, template_name="national_id_v1")
    assert seg_res.passed_quality_test is True
    assert seg_res.cropped_images is not None

    # 2. Multi-Engine OCR: Ensemble on cropped fields
    template = load_template("national_id_v1")
    ocr = EnsembleOCR()
    ocr_fields = {}
    for field in template.fields:
        if field.name in seg_res.cropped_images:
            crop_img = seg_res.cropped_images[field.name]
            ocr_fields[field.name] = ocr.recognize(crop_img, lang=field.lang, psm=field.psm)

    # 3. Domain Extraction: Parse names, dates, ID format
    doc = extract_national_id(ocr_fields)
    assert doc.name is not None
    assert doc.id_number is not None

    # 4. Verification Rules Engine: Evaluate rules
    result = verify_national_id(doc)

    assert result.document_type == "national_id"
    assert len(result.rule_results) == 4
    # The sample test ID card has an expiry date in 1991, so it fails expiry
    assert result.status == VerificationStatus.FAILED
    expiry_rule = next(r for r in result.rule_results if r.rule_name == "document_expiry")
    assert expiry_rule.status == VerificationStatus.FAILED
