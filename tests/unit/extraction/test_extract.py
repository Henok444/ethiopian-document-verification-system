import numpy as np

from src.cv.templates import Document, Template
from src.extraction.extract import (
    derive_expiry,
    extract_from_lines,
    extract_from_template,
    parse_field,
)
from src.ocr.base import OCRResult
from src.ocr.engines import Language
from src.ocr.line_reader import OCRLine


def line(text, bbox, line_id=0):
    return OCRLine(text=text, confidence=0.95, bbox=bbox, line_id=line_id)


OROMO_ID = [
    line("Maqaa Guutuu:- BAHAMUD WOLIYYEE ABDOO", (30, 140, 760, 170), 3),
    line(
        "Saala:- Dhiira Umrii:- 26 Guy. Dhal.:- 1996 Lakk.W.Ee:- 1866/2017",
        (30, 175, 790, 205),
        5,
    ),
    line("Guyyaa Kenname:- 30/05/2017", (30, 400, 520, 430), 26),
]


def test_lines_extract_requested_fields_and_say_where_from():
    values = extract_from_lines(
        OROMO_ID,
        Document.ID_CARD,
        Language.AFAAN_OROMO,
        ["name", "sex", "date_of_birth", "id_number", "issue_date", "expiry_date"],
    )
    assert values["name"].value == "BAHAMUD WOLIYYEE ABDOO"
    assert values["name"].source == "line 3"
    assert values["sex"].value == "male"
    assert values["date_of_birth"].value == "1996"
    assert values["id_number"].value == "1866/2017"
    assert values["issue_date"].value == "30/05/2017 EC (2025-02-07)"
    assert not values["expiry_date"].found
    assert values["expiry_date"].source == "no label known for this field"


def test_expiry_is_derived_from_the_issue_date():
    values = extract_from_lines(
        OROMO_ID, Document.ID_CARD, Language.AFAAN_OROMO, ["issue_date", "expiry_date"]
    )
    derive_expiry(values, validity_years=1)
    assert values["expiry_date"].value == "30/05/2018 EC (2026-02-07)"
    assert values["expiry_date"].source == "derived: issue date + 1 year(s)"


def test_landholder_co_holders_are_kept():
    lines = [
        line("Maqaa Abbaa Qabiyyee/ootaa", (99, 193, 253, 222)),
        line("NAGGASAA LAMMAA BAADHAADHA", (117, 212, 294, 238)),
        line("ASHEETI WARQUU ABBABAA", (115, 240, 261, 263)),
        line("Bal'ina/hek 0.71", (84, 270, 202, 295)),
    ]
    values = extract_from_lines(
        lines,
        Document.LAND_CERTIFICATE,
        Language.AFAAN_OROMO,
        ["landholder_name", "area"],
    )
    assert values["landholder_name"].value == "NAGGASAA LAMMAA BAADHAADHA"
    assert [n.full_name for n in values["landholder_name"].additional] == [
        "ASHEETI WARQUU ABBABAA"
    ]
    assert values["area"].value == "0.71"


def test_template_reads_each_box_with_the_recognizer():
    page = np.zeros((540, 856, 3), np.uint8)
    template = Template(
        "t", Document.ID_CARD, (856, 540), {"name": (0.25, 0.1, 0.75, 0.4)}
    )
    shapes = []

    def recognize(crop):
        shapes.append(crop.shape)
        return OCRResult(text="Abebe Kebede Tesema", confidence=0.9)

    values, crops = extract_from_template(
        page, template, ["name", "id_number"], recognize, Language.ENGLISH
    )
    assert values["name"].value == "Abebe Kebede Tesema"
    assert values["name"].source == "template box"
    assert not values["id_number"].found
    assert values["id_number"].source == "no box in this template"
    assert shapes == [(162, 428, 3)]
    assert [label for label, _ in crops] == ["name"]


def test_parse_field_keeps_the_ocr_text_when_nothing_parses():
    value = parse_field("issue_date", "smudge", 0.4, Language.AMHARIC, "template box")
    assert not value.found
    assert value.raw_text == "smudge"
