import json

import cv2
import numpy as np
from fastapi.testclient import TestClient

import src.pipeline as pipeline
from app.api.main import app
from app.api.services import verification_service
from src.cv.segmenter import SegmentResult
from src.extraction.schemas import ExtractedDocument, NameField
from src.ocr_for_land_certificate_document import Language
from src.verification.schemas import VerificationStatus


def test_rejected_id_image_fails_without_reading_the_land_certificate(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        pipeline,
        "segment_id",
        lambda image, template_name: SegmentResult(False, ["too dark"], None),
    )
    monkeypatch.setattr(
        pipeline,
        "read_land_certificate",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("land was read")),
    )

    result = pipeline.verify_loan_application(
        "id.png", "land.png", Language.AMHARIC, use_id_template=True, debug_dir=tmp_path
    )

    assert result.status == VerificationStatus.FAILED
    assert result.id_result.rule_results[0].message == "too dark"
    assert result.land_result is None
    saved = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert saved["status"] == "failed"


def person(full_name):
    first, father, grandfather = full_name.split()
    return NameField(first, father, grandfather, full_name, confidence=0.95)


def test_both_documents_flow_into_the_cross_document_check(monkeypatch):
    id_doc = ExtractedDocument("national_id", name=person("Abebe Kebede Tesema"))
    land_doc = ExtractedDocument("land_certificate", name=person("Abebe Kebede Tesema"))
    monkeypatch.setattr(
        pipeline, "read_id_with_template", lambda image, t: (id_doc, [])
    )
    monkeypatch.setattr(
        pipeline, "read_land_certificate", lambda image, lang, debug_dir: land_doc
    )

    result = pipeline.verify_loan_application(
        "id.png",
        "land.png",
        Language.AFAAN_OROMO,
        woreda="Lumee",
        use_id_template=True,
    )

    assert result.name_match.status == VerificationStatus.PASSED
    assert result.land_result is not None
    assert result.woreda == "Lumee"


def test_id_is_read_with_lines_by_default_in_the_land_language(tmp_path, monkeypatch):
    calls = []
    kebele = ExtractedDocument("kebele_id", name=person("Abebe Kebede Tesema"))
    land_doc = ExtractedDocument("land_certificate", name=person("Abebe Kebede Tesema"))

    def fake_lines(image, language, debug_dir):
        calls.append((language, debug_dir))
        return kebele

    monkeypatch.setattr(pipeline, "read_id_with_lines", fake_lines)
    monkeypatch.setattr(
        pipeline,
        "read_id_with_template",
        lambda *a: (_ for _ in ()).throw(AssertionError("template was used")),
    )
    monkeypatch.setattr(
        pipeline, "read_land_certificate", lambda image, lang, debug_dir: land_doc
    )

    result = pipeline.verify_loan_application(
        "id.png", "land.png", Language.AFAAN_OROMO, debug_dir=tmp_path
    )
    pipeline.verify_loan_application(
        "id.png", "land.png", Language.AFAAN_OROMO, id_language=Language.AMHARIC
    )

    assert calls == [
        (Language.AFAAN_OROMO, tmp_path / "id"),
        (Language.AMHARIC, None),
    ]
    assert result.id_result.document_type == "kebele_id"


def png_bytes():
    ok, buf = cv2.imencode(".png", np.full((40, 60, 3), 255, np.uint8))
    return buf.tobytes()


def test_loan_endpoint_returns_the_decision(monkeypatch):
    calls = {}

    def fake_verify(
        id_image, land_image, land_language, woreda, id_language, use_id_template
    ):
        calls.update(
            language=land_language,
            woreda=woreda,
            shape=id_image.shape,
            id_language=id_language,
            use_id_template=use_id_template,
        )
        return pipeline._rejected_id(["too dark"], woreda)

    monkeypatch.setattr(verification_service, "verify_loan_application", fake_verify)

    response = TestClient(app).post(
        "/verify/loan",
        files={
            "id_image": ("id.png", png_bytes(), "image/png"),
            "land_image": ("land.png", png_bytes(), "image/png"),
        },
        data={
            "land_language": "afaan_oromo",
            "woreda": "Lumee",
            "id_language": "amharic",
            "use_id_template": "true",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "failed"
    assert body["id_result"]["rule_results"][0]["message"] == "too dark"
    assert body["land_result"] is None
    assert calls == {
        "language": Language.AFAAN_OROMO,
        "woreda": "Lumee",
        "shape": (40, 60, 3),
        "id_language": Language.AMHARIC,
        "use_id_template": True,
    }


def test_loan_endpoint_optional_fields_default(monkeypatch):
    calls = {}

    def fake_verify(**kwargs):
        calls.update(kwargs)
        return pipeline._rejected_id(["too dark"], None)

    monkeypatch.setattr(verification_service, "verify_loan_application", fake_verify)
    response = TestClient(app).post(
        "/verify/loan",
        files={
            "id_image": ("id.png", png_bytes(), "image/png"),
            "land_image": ("land.png", png_bytes(), "image/png"),
        },
        data={"land_language": "amharic"},
    )
    assert response.status_code == 200
    assert calls["id_language"] is None
    assert calls["use_id_template"] is False
    assert calls["woreda"] is None


def test_loan_endpoint_rejects_non_images():
    response = TestClient(app).post(
        "/verify/loan",
        files={
            "id_image": ("id.txt", b"hello", "text/plain"),
            "land_image": ("land.png", png_bytes(), "image/png"),
        },
        data={"land_language": "amharic"},
    )
    assert response.status_code == 400


def test_loan_endpoint_rejects_undecodable_images():
    response = TestClient(app).post(
        "/verify/loan",
        files={
            "id_image": ("id.png", b"not a png", "image/png"),
            "land_image": ("land.png", png_bytes(), "image/png"),
        },
        data={"land_language": "amharic"},
    )
    assert response.status_code == 400
    assert "could not be decoded" in response.json()["detail"]
