from datetime import date

import numpy as np
import pytest

import src.pipeline.runner as run_module
from src.cv.line_detector import TextLine
from src.cv.rectifier import RectifyResult
from src.cv.templates import Document, Template, save_template
from src.ocr.base import OCRResult
from src.ocr.engines import Language
from src.pipeline import (
    CropMode,
    DocumentOptions,
    NoTemplateError,
    RunOptions,
    catalog,
    run,
)
from src.verification.schemas import VerificationStatus

TODAY = date(2026, 11, 26)
PAGE = np.zeros((540, 856, 3), np.uint8)


def options(**kwargs):
    return DocumentOptions(language=Language.AFAAN_OROMO, **kwargs)


# --- options -----------------------------------------------------------------------


def test_fields_needed_by_rules_outputs_and_checks_are_added():
    opts = options(fields=["sex"], verify=["expiry"], outputs=["field:id_number"])
    assert opts.fields_to_extract(Document.ID_CARD, extra=("name",)) == [
        "name",
        "id_number",
        "issue_date",
        "expiry_date",
        "sex",
    ]


@pytest.mark.parametrize(
    ("run_options", "message"),
    [
        (RunOptions(), "at least one document"),
        (RunOptions(id_card=options(fields=["woreda"])), "Unknown id_card field"),
        (
            RunOptions(id_card=options(verify=["woreda"])),
            "Unknown id_card verification",
        ),
        (RunOptions(id_card=options(crop=CropMode.TEMPLATE)), "needs a template"),
        (
            RunOptions(land_certificate=options(crop=CropMode.LEGACY)),
            "legacy crop is not offered",
        ),
        (
            RunOptions(
                id_card=DocumentOptions(Language.ENGLISH, crop=CropMode.LEGACY),
                land_certificate=DocumentOptions(Language.ENGLISH),
            ),
            "auto crop has no english labels",
        ),
        (
            RunOptions(land_certificate=DocumentOptions(language=Language.ENGLISH)),
            "no english labels",
        ),
        (RunOptions(id_card=options(), cross=["name"]), "needs both documents"),
        (
            RunOptions(id_card=options(), land_certificate=options(), cross=["x"]),
            "Unknown cross",
        ),
    ],
)
def test_invalid_options_are_rejected(run_options, message):
    with pytest.raises(ValueError, match=message):
        run_options.validate()


def test_options_from_dict():
    parsed = RunOptions.from_dict(
        {
            "id_card": {
                "language": "amharic",
                "crop": "template",
                "template": "tekeze",
                "ocr_engine": "surya",
                "fields": ["name"],
            },
            "cross": ["name"],
        }
    )
    assert parsed.id_card.crop == CropMode.TEMPLATE
    assert parsed.id_card.ocr_engine == "surya"
    assert parsed.land_certificate is None


def test_catalog_lists_every_choice():
    c = catalog()
    assert set(c["documents"]) == {"id_card", "land_certificate"}
    assert "field:name" in c["documents"]["id_card"]["outputs"]
    assert "boxes" in c["documents"]["land_certificate"]["outputs"]
    assert c["cross"] == {"name": "Borrower's ID name matches a landholder"}
    assert c["documents"]["id_card"]["crop_modes"] == ["auto", "template", "legacy"]
    assert c["documents"]["land_certificate"]["crop_modes"] == ["auto", "template"]


# --- running with fake CV and OCR ---------------------------------------------------


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.setattr("src.cv.templates.TEMPLATE_DIR", tmp_path)
    save_template(
        Template(
            "Ganda 01", Document.ID_CARD, (856, 540), {"name": (0.25, 0.1, 0.75, 0.4)}
        )
    )
    monkeypatch.setattr(
        run_module,
        "rectify_document",
        lambda image, w, h: RectifyResult(PAGE, False, None, 0.1),
    )
    land_lines = [
        TextLine((0, 0, 300, 30), np.zeros((30, 300, 3), np.uint8)),
        TextLine((0, 40, 300, 70), np.zeros((30, 300, 3), np.uint8)),
    ]
    monkeypatch.setattr(run_module, "detect_lines", lambda image: land_lines)
    texts = iter(["Maqaa Abbaa Qabiyyee:", "Caalaa Bultum Gammachuu"])
    monkeypatch.setattr(
        run_module,
        "recognizer",
        lambda engine, language: (
            lambda crop: OCRResult(
                text="Caalaa Bultum Gammachuu" if crop.shape[0] == 162 else next(texts),
                confidence=0.9,
            )
        ),
    )
    monkeypatch.setattr(run_module, "label_recognizers", lambda language: ())
    monkeypatch.setattr(
        run_module, "script_recognizer", lambda: lambda crop: OCRResult("Latin", 0.9)
    )


def full_options(**id_kwargs):
    return RunOptions(
        id_card=options(crop=CropMode.TEMPLATE, template="Ganda 01", **id_kwargs),
        land_certificate=options(outputs=["boxes", "crops", "ocr_text", "rectified"]),
        cross=["name"],
    )


def test_run_template_id_and_auto_land_then_cross_check(fake):
    result = run(
        full_options(outputs=["rectified", "boxes"], verify=["name"]),
        PAGE,
        PAGE,
        today=TODAY,
    )

    assert result.cross.status == VerificationStatus.PASSED
    assert result.status == VerificationStatus.PASSED
    assert result.id_card.fields["name"].value == "Caalaa Bultum Gammachuu"
    assert set(result.id_card.images) == {"rectified", "boxes"}
    assert any("only resized" in n for n in result.id_card.notes)
    land = result.land_certificate
    assert land.fields["landholder_name"].value == "Caalaa Bultum Gammachuu"
    assert set(land.images) == {"boxes"}
    assert len(land.crops) == 2
    assert [r["status"] for r in land.ocr_text] == ["kept", "kept"]
    assert any("No rectified image" in n for n in land.notes)


def test_missing_template_fails_before_any_ocr(fake, monkeypatch):
    monkeypatch.setattr(
        run_module, "detect_lines", lambda image: pytest.fail("OCR ran")
    )
    opts = full_options()
    opts.id_card.template = "Nowhere"
    with pytest.raises(NoTemplateError, match="no id_card template named 'Nowhere'"):
        run(opts, PAGE, PAGE)


def test_options_without_an_image_are_rejected(fake):
    with pytest.raises(ValueError, match="no image"):
        run(full_options(), PAGE, None)


def test_nothing_verified_gives_no_status(fake):
    opts = RunOptions(land_certificate=options(fields=["landholder_name"]))
    assert run(opts, land_image=PAGE).status is None


def test_legacy_crop_uses_the_opencv_cropper(fake, monkeypatch):
    monkeypatch.setattr(
        run_module, "detect_lines", lambda image: pytest.fail("docTR ran")
    )
    lines = [
        TextLine((0, 0, 300, 30), np.zeros((30, 300, 3), np.uint8)),
        TextLine((0, 40, 300, 70), np.zeros((30, 300, 3), np.uint8)),
    ]
    monkeypatch.setattr(run_module, "legacy_lines", lambda image: lines)
    texts = iter(["Maqaa Guutuu:", "Caalaa Bultum Gammachuu"])
    monkeypatch.setattr(
        run_module,
        "recognizer",
        lambda engine, language: lambda crop: OCRResult(next(texts), 0.9),
    )
    opts = RunOptions(
        id_card=options(crop=CropMode.LEGACY, fields=["name"], outputs=["rectified"])
    )
    result = run(opts, id_image=PAGE).id_card
    assert result.fields["name"].value == "Caalaa Bultum Gammachuu"
    assert any("legacy crop reads the photo as is" in n for n in result.notes)
