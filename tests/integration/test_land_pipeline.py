"""Real-image land certificate pipeline. Takes minutes on CPU: run with RUN_SLOW=1."""

import os
from datetime import date
from pathlib import Path

import pytest

from src.ocr_for_land_certificate_document import Language
from src.pipeline import read_land_certificate
from src.verification.schemas import VerificationStatus
from src.verification_for_land_certificate_document import verify_land_certificate

pytestmark = pytest.mark.skipif(
    not os.environ.get("RUN_SLOW"), reason="slow OCR test; set RUN_SLOW=1"
)


def load(name):
    path = Path("data/test_image") / name
    if not path.exists():
        pytest.skip(f"{path} not found")
    return path


def test_amharic_map_certificate():
    doc = read_land_certificate(load("j.png"), Language.AMHARIC)

    assert doc.raw_fields["region"].value == "አማራ"
    assert doc.raw_fields["woreda"].value == "ፎገራ"
    assert doc.raw_fields["parcel_id"].value == "AM/CC/49/29/1308/4"
    assert doc.name is not None


def test_oromo_map_certificate():
    doc = read_land_certificate(load("cer_3.png"), Language.AFAAN_OROMO)

    assert doc.raw_fields["region"].value == "Oromiyaa"
    assert doc.raw_fields["woreda"].value == "Lumee"
    assert doc.raw_fields["area"].value == "0.71"
    assert doc.name.full_name.startswith("NAGGASAA")
    assert len(doc.additional_names) == 1

    result = verify_land_certificate(doc, today=date(2026, 11, 25))
    statuses = {r.rule_name: r.status for r in result.rule_results}
    assert statuses["landholder_name"] == VerificationStatus.PASSED
    assert statuses["land_location"] == VerificationStatus.PASSED
