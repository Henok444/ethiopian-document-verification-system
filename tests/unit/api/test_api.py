import base64
import json

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

import src.pipeline.runner as run_module
from app.api.main import app
from app.api.services import pipeline_service
from src.cv.rectifier import RectifyResult
from src.cv.templates import Document, Template, load_template, save_template
from src.extraction.names import name_from_text
from src.extraction.schemas import FieldValue
from src.pipeline.runner import DocumentResult, RunResult
from src.verification.schemas import RuleResult, VerificationResult, VerificationStatus

client = TestClient(app)


def png(height=40, width=60):
    ok, buf = cv2.imencode(".png", np.full((height, width, 3), 255, np.uint8))
    return buf.tobytes()


@pytest.fixture
def templates(tmp_path, monkeypatch):
    monkeypatch.setattr("src.cv.templates.TEMPLATE_DIR", tmp_path)
    save_template(
        Template(
            "Ganda 01", Document.ID_CARD, (856, 540), {"name": (0.1, 0.1, 0.9, 0.3)}
        )
    )
    return tmp_path


def test_options_catalog():
    body = client.get("/options").json()
    assert "id_card" in body["documents"] and "cross" in body


def test_list_and_get_templates(templates):
    assert client.get("/templates/id_card").json() == {"templates": ["Ganda 01"]}
    assert client.get("/templates/land_certificate").json() == {"templates": []}
    one = client.get("/templates/id_card/ganda 01").json()
    assert one["page_size"] == [856, 540]
    assert client.get("/templates/id_card/none").status_code == 404


def test_save_template(templates):
    body = {
        "name": "Map card",
        "document": "land_certificate",
        "page_size": [1414, 1000],
        "fields": {"woreda": [0.5, 0.4, 0.7, 0.5]},
    }
    assert client.post("/templates", json=body).status_code == 201
    assert load_template(Document.LAND_CERTIFICATE, "Map card").fields == {
        "woreda": (0.5, 0.4, 0.7, 0.5)
    }
    assert client.post("/templates", json=body).status_code == 409
    assert client.post("/templates", json=body | {"overwrite": True}).status_code == 201


@pytest.mark.parametrize(
    "fields",
    [{}, {"name": [0.1, 0.1, 0.9, 0.3]}, {"woreda": [0.7, 0.4, 0.5, 0.5]}],
)
def test_save_template_rejects_bad_fields(templates, fields):
    body = {
        "name": "x",
        "document": "land_certificate",
        "page_size": [1414, 1000],
        "fields": fields,
    }
    assert client.post("/templates", json=body).status_code == 422


def test_rectify_for_template(monkeypatch):
    import app.api.v1.endpoints.templates as endpoint

    monkeypatch.setattr(
        endpoint,
        "rectify_document",
        lambda image, w, h: RectifyResult(
            np.zeros((h, w, 3), np.uint8), True, None, 0.9
        ),
    )
    response = client.post(
        "/templates/rectify",
        files={"image": ("id.png", png(), "image/png")},
        data={"page_shape": "a4_portrait"},
    )
    body = response.json()
    assert body["page_size"] == [1000, 1414] and body["corners_found"] is True
    decoded = cv2.imdecode(np.frombuffer(base64.b64decode(body["image"]), np.uint8), 1)
    assert decoded.shape == (1414, 1000, 3)
    bad = client.post(
        "/templates/rectify",
        files={"image": ("id.png", png(), "image/png")},
        data={"page_shape": "letter"},
    )
    assert bad.status_code == 422


def post_run(options, files=None):
    files = files or {"id_image": ("id.png", png(), "image/png")}
    return client.post("/run", data={"options": json.dumps(options)}, files=files)


def name_value():
    text = "Caalaa Bultum Gammachuu"
    return FieldValue(
        "name", text, 0.9, text, "template box", name_from_text(text, 0.9)
    )


def test_run_returns_only_the_chosen_outputs(monkeypatch):
    seen = {}

    def fake_run(options, id_image=None, land_image=None):
        seen.update(options=options, shape=id_image.shape, land=land_image)
        rule = RuleResult("name", VerificationStatus.PASSED, "Name found", "Caalaa")
        return RunResult(
            VerificationStatus.PASSED,
            id_card=DocumentResult(
                Document.ID_CARD,
                {"name": name_value(), "sex": FieldValue("sex", None)},
                VerificationResult(
                    VerificationStatus.PASSED, [rule], "id_card", "1 rule"
                ),
                images={"boxes": np.zeros((10, 20, 3), np.uint8)},
                crops=[("name", np.zeros((5, 9, 3), np.uint8))],
            ),
        )

    monkeypatch.setattr(pipeline_service, "run", fake_run)
    options = {
        "id_card": {
            "language": "afaan_oromo",
            "fields": ["name", "sex"],
            "verify": ["name"],
            "outputs": ["field:name", "boxes", "crops"],
        }
    }
    body = post_run(options).json()

    assert body["status"] == "passed"
    assert [f["field"] for f in body["id_card"]["fields"]] == ["name"]  # sex not shown
    assert body["id_card"]["fields"][0]["value"] == "Caalaa Bultum Gammachuu"
    assert body["id_card"]["verification"]["rules"][0]["status"] == "passed"
    assert set(body["id_card"]["images"]) == {"boxes"}
    assert body["id_card"]["crops"][0]["label"] == "name"
    assert body["land_certificate"] is None and body["cross"] is None
    assert seen["shape"] == (40, 60, 3) and seen["land"] is None


@pytest.mark.parametrize(
    ("options", "status"),
    [
        ("not json", 422),
        ({"id_card": {"language": "klingon"}}, 422),
        ({"id_card": {"language": "amharic", "crop": "template"}}, 422),
    ],
)
def test_run_rejects_bad_options(options, status):
    raw = options if isinstance(options, str) else json.dumps(options)
    response = client.post(
        "/run",
        data={"options": raw},
        files={"id_image": ("id.png", png(), "image/png")},
    )
    assert response.status_code == status


def test_run_missing_template_is_404(templates, monkeypatch):
    monkeypatch.setattr(
        run_module, "detect_lines", lambda image: pytest.fail("OCR ran")
    )
    response = post_run(
        {"id_card": {"language": "amharic", "crop": "template", "template": "Nowhere"}}
    )
    assert response.status_code == 404
    assert "no id_card template named 'Nowhere'" in response.json()["detail"]


def test_run_needs_the_image_for_each_document():
    response = client.post(
        "/run", data={"options": json.dumps({"id_card": {"language": "amharic"}})}
    )
    assert response.status_code == 422


def test_run_rejects_non_images():
    response = post_run(
        {"id_card": {"language": "amharic"}},
        files={"id_image": ("id.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 400
