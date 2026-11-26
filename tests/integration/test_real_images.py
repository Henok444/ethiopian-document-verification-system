"""The real models on real documents. Takes minutes on CPU: run with RUN_SLOW=1."""

import os
from datetime import date
from pathlib import Path

import pytest

from src.cv.templates import Document
from src.ocr.engines import Language
from src.pipeline import CropMode, DocumentOptions, RunOptions, process_document, run
from src.verification.schemas import VerificationStatus

pytestmark = pytest.mark.skipif(
    not os.environ.get("RUN_SLOW"), reason="slow OCR test; set RUN_SLOW=1"
)


def image(path):
    if not Path(path).exists():
        pytest.skip(f"{path} not found")
    return path


def test_amharic_land_certificate_auto_crop():
    result = process_document(
        image("data/test_image/j.png"),
        Document.LAND_CERTIFICATE,
        DocumentOptions(
            language=Language.AMHARIC,
            fields=["landholder_name", "region", "woreda", "parcel_id"],
        ),
    )
    assert result.fields["region"].value == "አማራ"
    assert result.fields["woreda"].value == "ፎገራ"
    assert result.fields["parcel_id"].value == "AM/CC/49/29/1308/4"


def test_oromo_land_certificate_auto_crop():
    result = process_document(
        image("data/test_image/cer_3.png"),
        Document.LAND_CERTIFICATE,
        DocumentOptions(
            language=Language.AFAAN_OROMO,
            fields=["landholder_name", "woreda", "area"],
        ),
    )
    assert result.fields["woreda"].value == "Lumee"
    assert result.fields["area"].value == "0.71"
    assert result.fields["landholder_name"].value.startswith("NAGGASAA")
    assert len(result.fields["landholder_name"].additional) == 1


def test_fayda_id_with_template_and_cross_check():
    result = run(
        RunOptions(
            id_card=DocumentOptions(
                language=Language.ENGLISH,
                crop=CropMode.TEMPLATE,
                template="national_id_v1",
                fields=["name", "expiry_date"],
                verify=["expiry"],
            ),
            land_certificate=DocumentOptions(
                language=Language.AFAAN_OROMO, fields=["landholder_name"]
            ),
            cross=["name"],
        ),
        id_image=image("data/test_image/id.jpg"),
        land_image=image("data/test_image/cer_3.png"),
        today=date(2026, 11, 26),
    )
    assert result.id_card.fields["name"].found
    assert result.cross.status == VerificationStatus.FAILED  # different people
