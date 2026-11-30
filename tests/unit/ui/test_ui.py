"""Drive the Streamlit app with Streamlit's AppTest and a fake API client."""

import base64
from pathlib import Path

import cv2
import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from app.ui.services import api_client
from src.pipeline import catalog

APP = str(Path(__file__).resolve().parents[3] / "app" / "ui" / "main.py")


def b64_png(height=540, width=856):
    ok, buf = cv2.imencode(".png", np.full((height, width, 3), 200, np.uint8))
    return base64.b64encode(buf.tobytes()).decode()


SAMPLE_RESULT = {
    "status": "failed",
    "cross": {
        "status": "failed",
        "checks": [
            {
                "rule_name": "name",
                "status": "failed",
                "message": "Name mismatch",
                "found": "a <-> b",
            }
        ],
    },
    "id_card": {
        "fields": [
            {
                "field": "name",
                "label": "Name",
                "value": "Abebe Kebede",
                "confidence": 0.9,
                "source": "template box",
                "raw_text": "Abebe Kebede",
                "additional": [],
            }
        ],
        "verification": {
            "status": "passed",
            "summary": "1 rule(s): PASSED",
            "rules": [
                {
                    "rule_name": "name",
                    "status": "passed",
                    "message": "Name found",
                    "found": "Abebe Kebede",
                }
            ],
        },
        "images": {"boxes": b64_png(40, 60)},
        "crops": [{"label": "name", "image": b64_png(10, 30)}],
        "ocr_text": [{"field": "name", "text": "Abebe Kebede", "confidence": 0.9}],
        "notes": [
            "The rectifier found no document corners; the photo was only resized"
        ],
    },
    "land_certificate": None,
}


@pytest.fixture(autouse=True)
def fake_api(monkeypatch):
    calls = {}
    client = api_client.PipelineAPIClient
    monkeypatch.setattr(client, "get_options", lambda self: catalog())
    monkeypatch.setattr(
        client,
        "get_templates",
        lambda self, document: ["tekeze"] if document == "id_card" else [],
    )

    def run(self, options, id_image=None, land_image=None):
        calls["run"] = options
        return SAMPLE_RESULT

    monkeypatch.setattr(client, "run", run)
    monkeypatch.setattr(
        client, "save_template", lambda self, t: calls.setdefault("saved", t)
    )
    return calls


def app() -> AppTest:
    return AppTest.from_file(APP, default_timeout=30).run()


def test_every_choice_is_offered_for_both_documents():
    at = app()
    assert not at.exception
    assert [t.label for t in at.tabs] == [
        "1. ID card",
        "2. Land certificate",
        "3. Cross-verification & run",
    ]
    labels = [m.label for m in at.multiselect]
    assert labels.count("Fields to extract") == 2
    assert labels.count("Checks on this document") == 2
    assert labels.count("What to show") == 2
    assert "Cross-checks between the two documents" in labels
    assert [s.label for s in at.selectbox].count("OCR engine") == 2


def test_run_without_images_asks_for_them(fake_api):
    at = app()
    at.button[-1].click().run()
    assert any(
        "Upload the ID card and land certificate image" in e.value for e in at.error
    )
    assert "run" not in fake_api


def test_legacy_crop_is_offered_for_the_id_card_only():
    at = app()
    assert at.radio(key="id_card_crop").options == [
        "Crop automatically (detect text lines, find printed labels)",
        "Crop using a template",
        "Legacy OpenCV cropper (original crop.py, then find printed labels)",
    ]
    assert len(at.radio(key="land_certificate_crop").options) == 2


def test_template_crop_offers_existing_templates():
    at = app()
    at.radio(key="id_card_crop").set_value("template").run()
    assert at.selectbox(key="id_card_template").options == ["tekeze"]


def test_template_creator_places_boxes_and_saves(fake_api):
    at = AppTest.from_file(APP, default_timeout=30)
    at.session_state["id_card_new_template"] = {
        "image": b64_png(),
        "page_size": [856, 540],
        "corners_found": True,
    }
    at.run()
    at.radio(key="id_card_crop").set_value("template").run()
    at.radio(key="id_card_template_mode").set_value("new").run()
    at.multiselect(key="id_card_new_template_fields").set_value(["name"]).run()
    at.slider(key="id_card_new_template_name_x").set_value((10.0, 55.0)).run()
    at.text_input(key="id_card_new_template_name").input("Ganda 01").run()
    at.button(key="id_card_new_template_save").click().run()

    assert not at.exception
    saved = fake_api["saved"]
    assert saved["name"] == "Ganda 01" and saved["document"] == "id_card"
    assert saved["fields"]["name"] == (0.1, 0.1, 0.55, 0.2)


def test_results_show_only_what_was_returned():
    def render(result):
        from app.ui.components.results import render_results

        render_results(result)

    at = AppTest.from_function(render, args=(SAMPLE_RESULT,), default_timeout=30)
    at.run()
    assert not at.exception
    assert any("FAILED" in e.value for e in at.error)
    assert any("only resized" in i.value for i in at.info)
    assert len(at.dataframe) == 2  # extracted fields + raw OCR text
