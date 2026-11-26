import json

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

import src.pipeline as pipeline
from app.api.main import app
from app.api.services import verification_service
from src.cv.segmenter import SegmentResult
from src.cv_for_kebele_id import KebeleTemplate, Script, save_template
from src.extraction.schemas import ExtractedDocument, NameField
from src.ocr_for_land_certificate_document import Language
from src.verification.name_check import verify_name_match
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


@pytest.fixture
def templates(tmp_path, monkeypatch):
    monkeypatch.setattr("src.cv_for_kebele_id.templates.TEMPLATE_DIR", tmp_path)
    save_template(KebeleTemplate("Ganda 01", Script.LATIN, (0.1, 0.1, 0.9, 0.3)))
    return tmp_path


def post_loan(data):
    return TestClient(app).post(
        "/verify/loan",
        files={
            "id_image": ("id.png", png_bytes(), "image/png"),
            "land_image": ("land.png", png_bytes(), "image/png"),
        },
        data=data,
    )


def test_kebeles_endpoint_lists_templates(templates):
    response = TestClient(app).get("/kebeles")
    assert response.status_code == 200
    assert response.json() == {"kebeles": ["Ganda 01"]}

    save_template(KebeleTemplate("Ganda 02", Script.GEEZ, (0, 0, 1, 1)))
    assert TestClient(app).get("/kebeles").json() == {
        "kebeles": ["Ganda 01", "Ganda 02"]
    }


def test_loan_endpoint_returns_the_name_check(templates, monkeypatch):
    calls = {}

    def fake_check(id_image, land_image, kebele, land_language):
        calls.update(language=land_language, shape=id_image.shape, kebele=kebele)
        return verify_name_match(
            ExtractedDocument("kebele_id", name=person("Abebe Kebede Tesema")),
            ExtractedDocument(
                "land_certificate", name=person("Caalaa Guddataa Tolasaa")
            ),
        )

    monkeypatch.setattr(verification_service, "check_names", fake_check)

    response = post_loan({"land_language": "afaan_oromo", "kebele": "Ganda 01"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "failed"
    assert body["id_name"] == "Abebe Kebede Tesema"
    assert body["land_names"] == ["Caalaa Guddataa Tolasaa"]
    assert body["kebele"] == "Ganda 01"
    assert body["name_match"]["rule_name"] == "cross_document_name_match"
    assert calls == {
        "language": Language.AFAAN_OROMO,
        "shape": (40, 60, 3),
        "kebele": "Ganda 01",
    }


def test_loan_endpoint_rejects_kebele_without_template(templates, monkeypatch):
    monkeypatch.setattr(
        verification_service,
        "check_names",
        lambda **k: (_ for _ in ()).throw(AssertionError("OCR ran")),
    )
    response = post_loan({"land_language": "amharic", "kebele": "Ganda 99"})
    assert response.status_code == 404
    assert response.json()["detail"] == "There is no template for kebele 'Ganda 99' yet"


def test_loan_endpoint_requires_a_kebele(templates):
    assert post_loan({"land_language": "amharic"}).status_code == 422


def test_loan_endpoint_rejects_non_images(templates):
    response = TestClient(app).post(
        "/verify/loan",
        files={
            "id_image": ("id.txt", b"hello", "text/plain"),
            "land_image": ("land.png", png_bytes(), "image/png"),
        },
        data={"land_language": "amharic", "kebele": "Ganda 01"},
    )
    assert response.status_code == 400


def test_loan_endpoint_rejects_undecodable_images(templates):
    response = TestClient(app).post(
        "/verify/loan",
        files={
            "id_image": ("id.png", b"not a png", "image/png"),
            "land_image": ("land.png", png_bytes(), "image/png"),
        },
        data={"land_language": "amharic", "kebele": "Ganda 01"},
    )
    assert response.status_code == 400
    assert "could not be decoded" in response.json()["detail"]
