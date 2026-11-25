import csv
import json
from datetime import date

import numpy as np

from src.cv_for_land_certificate_document import segmenter
from src.cv_for_land_certificate_document.line_detector import TextLine
from src.extraction_for_land_certificate_document import extract_land_certificate
from src.ocr.base import BaseOCR, OCRResult
from src.ocr_for_land_certificate_document import LandCertificateOCR, Language, OCRLine
from src.verification_for_land_certificate_document import verify_land_certificate


def blank_line(x, width, height=30):
    return TextLine(
        bbox=(x, 0, x + width, height), crop=np.full((height, width, 3), 255, np.uint8)
    )


def test_segment_writes_input_boxes_and_line_crops(tmp_path, monkeypatch):
    lines = [blank_line(0, 100), blank_line(150, 80)]
    monkeypatch.setattr(segmenter, "detect_lines", lambda image: lines)
    (tmp_path / "lines").mkdir()
    (tmp_path / "lines" / "line_099.png").write_bytes(b"stale")

    segmenter.segment(np.zeros((40, 300, 3), np.uint8), debug_dir=tmp_path)

    assert (tmp_path / "00_input.png").exists()
    assert (tmp_path / "01_lines.png").exists()
    crops = sorted(p.name for p in (tmp_path / "lines").iterdir())
    assert crops == ["line_000.png", "line_001.png"]


class ScriptedEngine(BaseOCR):
    def __init__(self, texts):
        self.texts = iter(texts)

    def recognize(self, image, lang="eng", psm=7):
        return OCRResult(text=next(self.texts), confidence=0.9)


def read_csv(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def test_reader_writes_every_line_with_its_status(tmp_path):
    lines = [
        blank_line(0, 200),
        blank_line(0, 5, height=5),
        blank_line(0, 200),
        blank_line(0, 22, height=20),
    ]
    reader = LandCertificateOCR(
        ScriptedEngine(["ወረዳ፡ ፎገራ", "", "በተጨማሪ የሙስሊሙ ማህበረሰብ እያነሳ ያለውን ፍትሃዊ"]),
        label_engine=ScriptedEngine(["ወረዳ ፎገራ"]),
    )

    kept = reader.read(lines, Language.AMHARIC, debug_dir=tmp_path)

    rows = read_csv(tmp_path / "02_ocr.csv")
    assert [r["status"] for r in rows] == [
        "kept",
        "dropped_too_small",
        "dropped_empty",
        "dropped_invented_text",
    ]
    assert rows[0]["text"] == "ወረዳ፡ ፎገራ"
    assert rows[0]["alt_text"] == "ወረዳ ፎገራ"
    assert [line.line_id for line in kept] == [0]


def ocr_line(text, bbox, line_id):
    return OCRLine(text=text, confidence=0.95, bbox=bbox, line_id=line_id)


def test_extraction_writes_fields_and_latin_rereads(tmp_path):
    lines = [
        ocr_line("ወረዳ፡ ፎገራ", (0, 0, 200, 30), line_id=4),
        ocr_line("የማሳ ስፋት፡", (0, 40, 120, 70), line_id=7),
        ocr_line("ዐብሃም", (150, 40, 220, 70), line_id=8),
    ]

    def reread(line):
        text = "0.4149" if line.line_id == 8 else ""
        return OCRLine(text, 0.9, line.bbox, line_id=line.line_id)

    extract_land_certificate(
        lines, Language.AMHARIC, reread_latin=reread, debug_dir=tmp_path
    )

    report = json.loads((tmp_path / "03_fields.json").read_text(encoding="utf-8"))
    assert report["fields"]["woreda"]["value"] == "ፎገራ"
    assert report["fields"]["woreda"]["label_line"]["line_id"] == 4
    assert report["fields"]["area"]["value"] == "0.4149"
    assert report["fields"]["area"]["label_line"]["line_id"] == 7
    assert report["fields"]["area"]["value_line"]["line_id"] == 8
    assert report["fields"]["landholder_name"] is None
    assert report["issue_date_parsed"] is None

    rereads = read_csv(tmp_path / "03_latin_rereads.csv")
    assert {"line_id": "8", "confidence": "0.9", "english_text": "0.4149"} in rereads


def test_verification_writes_rule_results(tmp_path):
    lines = [ocr_line("ወረዳ፡ ፎገራ", (0, 0, 200, 30), line_id=0)]
    doc = extract_land_certificate(lines, Language.AMHARIC)

    verify_land_certificate(doc, today=date(2026, 11, 25), debug_dir=tmp_path)

    report = json.loads((tmp_path / "04_verification.json").read_text(encoding="utf-8"))
    assert report["status"] == "failed"
    rules = {r["rule_name"]: r["status"] for r in report["rule_results"]}
    assert rules == {
        "landholder_name": "failed",
        "land_location": "passed",
        "issue_date": "needs_review",
    }
