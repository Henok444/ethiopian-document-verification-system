import json

import cv2
import numpy as np
import pytest

import src.cv_for_kebele_id.rectify_manual as rectify_manual
import src.kebele_pipeline as kebele_pipeline
from src.cv_for_kebele_id import KebeleTemplate, Script, save_template
from src.cv_for_kebele_id.rectifier import RectifyResult
from src.extraction.name import name_from_text
from src.extraction.schemas import ExtractedDocument, NameField
from src.extraction_for_land_certificate_document import extract_landholder_names
from src.ocr.base import OCRResult
from src.ocr_for_land_certificate_document import Language, OCRLine
from src.verification.name_check import verify_name_match
from src.verification.schemas import VerificationStatus

# --- extraction: names only ------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Caalaa Bultum Gammachuu", "Caalaa Bultum Gammachuu"),
        ("ሰጠኝ፡ዋለ፡ታደሰ፡ገብሬ", "ሰጠኝ ዋለ ታደሰ"),
        ("  BAHAMUD  WOLIYYEE 1866/2017 ", "BAHAMUD WOLIYYEE"),
        ("ሰጠኝዋለ", "ሰጠኝዋለ"),
    ],
)
def test_name_from_text(text, expected):
    assert name_from_text(text, 0.8).full_name == expected


@pytest.mark.parametrize("text", ["", "  ", "1866/2017", ":- /"])
def test_name_from_text_without_a_name(text):
    assert name_from_text(text) is None


def line(text, bbox):
    return OCRLine(text=text, confidence=0.95, bbox=bbox)


def test_extract_landholder_names_reads_only_names():
    lines = [
        line("Naannoo Oromiyaa", (99, 120, 220, 145)),
        line("Maqaa Abbaa Qabiyyee/ootaa", (99, 193, 253, 222)),
        line("NAGGASAA LAMMAA BAADHAADHA", (117, 212, 294, 238)),
        line("ASHEETI WARQUU ABBABAA", (115, 240, 261, 263)),
        line("Bal'ina/hek 0.71", (84, 270, 202, 295)),
    ]
    doc = extract_landholder_names(lines, Language.AFAAN_OROMO)

    assert doc.name.full_name == "NAGGASAA LAMMAA BAADHAADHA"
    assert [h.full_name for h in doc.additional_names] == ["ASHEETI WARQUU ABBABAA"]
    assert set(doc.raw_fields) == {"landholder_name"}


# --- verification: name match only ------------------------------------------------


def name(full_name):
    parts = full_name.split()
    return NameField(parts[0], parts[1], parts[2], full_name, 0.9)


def land(*holders):
    first, *rest = holders
    return ExtractedDocument(
        "land_certificate", name=name(first), additional_names=[name(h) for h in rest]
    )


def kebele_id(full_name):
    return ExtractedDocument("kebele_id", name=full_name and name(full_name))


def test_matching_name_passes():
    result = verify_name_match(
        kebele_id("Caalaa Bultum Gammachuu"), land("Caalaa Bultum Gammachuu")
    )
    assert result.status == VerificationStatus.PASSED
    assert result.id_name == "Caalaa Bultum Gammachuu"
    assert result.land_names == ["Caalaa Bultum Gammachuu"]


def test_matching_a_co_holder_passes():
    result = verify_name_match(
        kebele_id("Asheeti Warquu Abbabaa"),
        land("Naggasaa Lammaa Baadhaadha", "Asheeti Warquu Abbabaa"),
    )
    assert result.status == VerificationStatus.PASSED


def test_different_person_fails():
    result = verify_name_match(
        kebele_id("Abebe Kebede Tesema"), land("Caalaa Guddataa Tolasaa")
    )
    assert result.status == VerificationStatus.FAILED


def test_names_in_different_scripts_fail():
    result = verify_name_match(kebele_id("Abebe Kebede Tesema"), land("አበበ ከበደ ተሰማ"))
    assert result.status == VerificationStatus.FAILED


def test_unreadable_names_need_review(tmp_path):
    no_id_name = verify_name_match(kebele_id(None), land("Caalaa Bultum Gammachuu"))
    no_land_name = verify_name_match(
        kebele_id("Caalaa Bultum Gammachuu"),
        ExtractedDocument("land_certificate"),
        debug_dir=tmp_path,
    )
    assert no_id_name.status == VerificationStatus.NEEDS_REVIEW
    assert no_land_name.status == VerificationStatus.NEEDS_REVIEW
    saved = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert saved["status"] == "needs_review"


# --- the kebele pipeline ------------------------------------------------------------


class FakeEngine:
    def __init__(self, text, engine):
        self.text, self.engine, self.shapes = text, engine, []

    def recognize(self, image, *args, **kwargs):
        self.shapes.append(image.shape)
        return OCRResult(text=self.text, confidence=0.9, engine=self.engine)


class FakeOCR:
    def __init__(self):
        self.paddle = FakeEngine("Caalaa Bultum Gammachuu", "paddleocr")
        self.surya = FakeEngine("አበበ ከበደ ተሰማ", "surya_ethiopic")


RECTIFIED = np.zeros((540, 856, 3), np.uint8)


@pytest.fixture
def ocr(tmp_path, monkeypatch):
    monkeypatch.setattr("src.cv_for_kebele_id.templates.TEMPLATE_DIR", tmp_path)
    fake = FakeOCR()
    monkeypatch.setattr(kebele_pipeline, "_ocr", lambda: fake)
    monkeypatch.setattr(
        kebele_pipeline,
        "rectify",
        lambda image: RectifyResult(RECTIFIED, True, None, 0.95),
    )
    save_template(KebeleTemplate("Ganda 01", Script.LATIN, (0.25, 0.1, 0.75, 0.4)))
    save_template(KebeleTemplate("ነዋሪ", Script.GEEZ, (0.0, 0.0, 0.5, 0.5)))
    return fake


def test_latin_name_is_read_with_paddle_from_the_rectified_image(ocr, tmp_path):
    doc = kebele_pipeline.read_id_name(
        np.zeros((100, 100, 3), np.uint8), "Ganda 01", tmp_path / "dbg"
    )

    assert doc.document_type == "kebele_id"
    assert doc.name.full_name == "Caalaa Bultum Gammachuu"
    assert ocr.paddle.shapes == [(162, 428, 3)]  # the box on the 856x540 image
    assert ocr.surya.shapes == []
    assert (tmp_path / "dbg" / "rectified.png").exists()
    assert (tmp_path / "dbg" / "name_crop.png").exists()
    report = json.loads((tmp_path / "dbg" / "name.json").read_text(encoding="utf-8"))
    assert report["engine"] == "paddleocr"
    assert report["corners_found"] is True


def test_geez_name_is_read_with_surya(ocr):
    doc = kebele_pipeline.read_id_name(np.zeros((100, 100, 3), np.uint8), "ነዋሪ")
    assert doc.name.full_name == "አበበ ከበደ ተሰማ"
    assert ocr.paddle.shapes == []


def test_unknown_kebele_raises_before_any_ocr(ocr, monkeypatch):
    monkeypatch.setattr(
        kebele_pipeline,
        "read_landholder_names",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("land was read")),
    )
    with pytest.raises(kebele_pipeline.NoTemplateError, match="no template"):
        kebele_pipeline.check_names("id.png", "land.png", "Elsewhere", "amharic")
    assert ocr.paddle.shapes == []


def test_check_names_end_to_end(ocr, monkeypatch, tmp_path):
    monkeypatch.setattr(
        kebele_pipeline,
        "read_landholder_names",
        lambda image, language, debug_dir: land("Caalaa Bultum Gammachuu"),
    )
    result = kebele_pipeline.check_names(
        np.zeros((100, 100, 3), np.uint8),
        "land.png",
        "Ganda 01",
        Language.AFAAN_OROMO,
        debug_dir=tmp_path,
    )
    assert result.status == VerificationStatus.PASSED
    assert (tmp_path / "id" / "name.json").exists()
    assert (tmp_path / "result.json").exists()


# --- rectify_manual -----------------------------------------------------------------


def test_rectify_file_writes_the_rectified_image(tmp_path, monkeypatch):
    source = tmp_path / "card.png"
    cv2.imwrite(str(source), np.full((300, 500, 3), 200, np.uint8))
    monkeypatch.setattr(
        rectify_manual,
        "rectify_document",
        lambda image: RectifyResult(RECTIFIED, False, None, 0.1),
    )

    out = rectify_manual.rectify_file(source, output_dir=tmp_path / "out")

    assert out == tmp_path / "out" / "card_rectified.png"
    assert cv2.imread(str(out)).shape == (540, 856, 3)
