import pytest

from src.extraction.field_finder import (
    FieldSpec,
    find_fields,
)
from src.ocr.line_reader import OCRLine

NAME = FieldSpec("name", ("የባለ ይዞታው ስም",), max_words=3)
WOREDA = FieldSpec("woreda", ("ወረዳ",), max_words=2)
AREA = FieldSpec("area", ("የማሳ ስፋት",), value_pattern=r"\d+(?:[.,]\d+)?")


def line(text, bbox, confidence=1.0):
    return OCRLine(text=text, confidence=confidence, bbox=bbox)


def test_value_on_same_line_after_label():
    found = find_fields([line("ወረዳ፡ ፎገራ", (0, 0, 200, 30))], (WOREDA,))
    assert found["woreda"].value == "ፎገራ"
    assert found["woreda"].line_index == 0


def test_value_on_line_to_the_right():
    lines = [
        line("የማሳ ስፋት (ሄ/ር)፡", (0, 100, 200, 130)),
        line("0.4149", (300, 102, 380, 128)),
    ]
    found = find_fields(lines, (AREA,))
    assert found["area"].value == "0.4149"
    assert found["area"].line_index == 1


def test_value_on_line_below():
    lines = [
        line("የባለ ይዞታው ስም፡", (0, 0, 300, 30)),
        line("ሰጠኝ ዋለ", (0, 40, 150, 70)),
    ]
    found = find_fields(lines, (NAME,))
    assert found["name"].value == "ሰጠኝ ዋለ"


def test_label_matches_despite_ocr_errors():
    found = find_fields([line("የባለ ይዞታው ሥም፡ ሰጠኝ ዋለ", (0, 0, 300, 30))], (NAME,))
    assert found["name"].value == "ሰጠኝ ዋለ"
    assert 80 <= found["name"].label_score < 100


def test_label_match_ignores_vowel_order():
    region = FieldSpec("region", ("ክልል",), max_words=2)
    found = find_fields([line("ከልል፡ አማራ", (0, 0, 200, 30))], (region,))
    assert found["region"].value == "አማራ"
    assert found["region"].label_score == 100


def test_value_too_far_to_the_right_is_ignored():
    lines = [
        line("ወረዳ፡", (0, 0, 100, 30)),
        line("በመጪው ዓለም", (300, 2, 400, 28)),
    ]
    assert find_fields(lines, (WOREDA,)) == {}


LATIN_AREA = FieldSpec(
    "area", ("የማሳ ስፋት",), value_pattern=r"\d+(?:[.,]\d+)?", latin_value=True
)


def test_latin_value_is_read_from_english_reread():
    lines = [
        line("የማሳ ስፋት (ሄ/ር)፡", (0, 0, 120, 30)),
        line("ዐብሃም", (150, 0, 220, 30), confidence=0.4),
    ]

    def reread(ln):
        return line("0.4149" if ln.text == "ዐብሃም" else "", ln.bbox, confidence=0.9)

    found = find_fields(lines, (LATIN_AREA,), reread_latin=reread)
    assert found["area"].value == "0.4149"
    assert found["area"].confidence == pytest.approx(0.9)


def test_latin_value_falls_back_to_original_text():
    date_spec = FieldSpec(
        "date", ("የተሰጠበት ቀን",), value_pattern=r"\d{1,2} \S+ \d{4}", latin_value=True
    )
    found = find_fields(
        [line("የተሰጠበት ቀን፡ 9 ጥር 2016", (0, 0, 300, 30))],
        (date_spec,),
        reread_latin=lambda ln: line("garbled", ln.bbox),
    )
    assert found["date"].value == "9 ጥር 2016"


def test_label_found_in_second_reading_when_first_is_garbled():
    lines = [
        OCRLine("የእነማህየ፡ቃገር", 0.9, (0, 0, 120, 30), alt_texts=("የማሳ ስፋት (ሄ/ር)፡",)),
        line("0.4149", (150, 0, 220, 30)),
    ]
    found = find_fields(lines, (AREA,))
    assert found["area"].value == "0.4149"
    assert found["area"].label_score == 100


def test_same_line_value_comes_from_the_reading_that_matched_the_label():
    lines = [OCRLine("ውጪኡ፡ ፎገራ", 0.9, (0, 0, 200, 30), alt_texts=("ወረዳ፡ ፎገራ",))]
    assert find_fields(lines, (WOREDA,))["woreda"].value == "ፎገራ"


def test_weak_label_match_is_ignored_when_spec_requires_a_strong_one():
    strict_area = FieldSpec(
        "area", ("የማሳ ስፋት",), value_pattern=r"\d+", min_label_score=90
    )
    lines = [line("የማ ፋት 40", (0, 0, 200, 30))]  # label score 80
    assert find_fields(lines, (AREA,))["area"].value == "40"
    assert find_fields(lines, (strict_area,)) == {}


PARCEL = FieldSpec(
    "parcel_id",
    ("የማሳ መለያ ቁጥር",),
    value_pattern=r"[A-Za-z0-9][A-Za-z0-9/\-]{2,}",
    latin_value=True,
    fallback_pattern=r"\b[A-Z]{2}(?:/[A-Z0-9]+){3,}\b",
)


def test_fallback_pattern_finds_value_without_a_label():
    lines = [
        line("የእነማህየ፡ቃገር", (0, 0, 120, 30)),
        line("ለዘ፡ይህንን፡ወንጌል", (150, 0, 300, 30), confidence=0.4),
    ]

    def reread(ln):
        text = "AM/CC/49/29/1308/4" if ln.text.startswith("ለዘ") else "em ome"
        return line(text, ln.bbox, confidence=0.85)

    found = find_fields(lines, (PARCEL,), reread_latin=reread)
    assert found["parcel_id"].value == "AM/CC/49/29/1308/4"
    assert found["parcel_id"].label_score == 0
    assert found["parcel_id"].line_index == 1
    assert found["parcel_id"].confidence == pytest.approx(0.85)


def test_fallback_pattern_ignores_short_codes():
    lines = [line("1326480", (0, 0, 120, 30)), line("60 ሜትር", (0, 40, 120, 70))]
    assert find_fields(lines, (PARCEL,), reread_latin=lambda ln: ln) == {}


OROMO_NAME = FieldSpec(
    "name",
    ("Maqaa Abbaa Qabiyyee", "Maqaa Abbaa Qabiyyee/ootaa"),
    max_words=3,
)


def test_value_split_into_boxes_on_one_row_is_joined():
    lines = [
        line("Maqaa Abbaa Qabiyyee/ootaa", (99, 193, 253, 222)),
        line("NAGGASAAL", (117, 212, 185, 238)),
        line("LAMMAA SAADHAAOHA", (173, 216, 294, 243)),
        line("ASHEETI WARQUU ABBABAA", (115, 235, 261, 263)),
    ]
    found = find_fields(lines, (OROMO_NAME,))
    assert found["name"].value == "NAGGASAAL LAMMAA SAADHAAOHA"
    assert found["name"].line_index == 1


def test_boxes_far_apart_on_one_row_are_not_joined():
    lines = [
        line("Maqaa Abbaa Qabiyyee:", (0, 0, 250, 30)),
        line("Caalaa Bultum", (0, 40, 150, 70)),
        line("1264", (400, 42, 440, 68)),
    ]
    assert find_fields(lines, (OROMO_NAME,))["name"].value == "Caalaa Bultum"


def test_longer_label_is_preferred_when_scores_are_close():
    lines = [
        line("Maqaa Abbaa Qabiyyec/ootaa", (99, 193, 253, 222)),
        line("NAGGASAA LAMMAA", (117, 212, 294, 238)),
    ]
    found = find_fields(lines, (OROMO_NAME,))
    assert found["name"].value == "NAGGASAA LAMMAA"
    assert found["name"].label_line_index == 0


def test_latin_value_without_reread_uses_original_text():
    lines = [line("የማሳ ስፋት፡ 0.25", (0, 0, 200, 30))]
    assert find_fields(lines, (LATIN_AREA,))["area"].value == "0.25"


def test_max_words_trims_trailing_text_and_splits_on_ethiopic_wordspace():
    found = find_fields(
        [line("የባለ ይዞታው ስም፡ማህሌት፡ንጉሴ፡ገብሬ፡በቀን 12", (0, 0, 400, 30))], (NAME,)
    )
    assert found["name"].value == "ማህሌት ንጉሴ ገብሬ"


def test_value_pattern_skips_lines_without_a_match():
    lines = [
        line("የማሳ ስፋት", (0, 0, 120, 30)),
        line("ሄክታር", (200, 2, 260, 28)),
        line("0.25", (0, 40, 60, 70)),
    ]
    found = find_fields(lines, (AREA,))
    assert found["area"].value == "0.25"


def test_confidence_combines_ocr_and_label_scores():
    found = find_fields([line("ወረዳ፡ ፎገራ", (0, 0, 200, 30), confidence=0.9)], (WOREDA,))
    assert found["woreda"].confidence == pytest.approx(0.9)


def test_missing_label_is_not_returned():
    assert find_fields([line("ቀበሌ፡ አዲስ", (0, 0, 200, 30))], (WOREDA,)) == {}


# The Fayda card prints the label and each value in both scripts:
#   line 4: ሙሉ ስም / First, Middle, Surname
#   line 5: ሙከራ ሙከራ ሙከራ      (Amharic name)
#   line 6: Test Test Test      (English name)
FAYDA_NAME_LABEL = (
    "First, Middle, Surname",
    "Full Name",
    "Given Name",
    "Name",
)


def fayda_lines(label_text, alt_texts=()):
    return [
        OCRLine(
            label_text, 0.9, (440, 408, 668, 428), alt_texts=alt_texts, script="geez"
        ),
        OCRLine("ሙከራ፡ሙከራ፡ሙከራ", 0.9, (440, 430, 622, 452), script="geez"),
        OCRLine("Test Test Test", 0.9, (440, 454, 615, 478), script="latin"),
    ]


def test_english_document_skips_the_amharic_value_line():
    spec = FieldSpec("name", FAYDA_NAME_LABEL, max_words=3)
    lines = fayda_lines("ngp/First,MiddleSurname")
    found = find_fields(lines, (spec,), value_script="latin")
    assert found["name"].value == "Test Test Test"
    assert found["name"].line_index == 2


def test_amharic_label_found_through_its_english_half():
    spec = FieldSpec("name", ("ስም ከነአያት", "ሙሉ ስም", *FAYDA_NAME_LABEL), max_words=3)
    # Surya and Tesseract both garbled the short Amharic label ("ሙስ ስም", "መስሰሞ").
    lines = fayda_lines(
        "ሙስ፡ስም፡/ ፑ፡፲፫፡ኢተ", ("መስሰሞ / ፻1(8ህ", "aot / First, Middle, Surname")
    )
    found = find_fields(lines, (spec,), value_script="geez")
    assert found["name"].value == "ሙከራ ሙከራ ሙከራ"
    assert found["name"].line_index == 1


def test_number_fields_ignore_the_script_filter():
    spec = FieldSpec("id_number", ("FCN",), value_pattern=r"\d{12}", latin_value=True)
    lines = [
        OCRLine("FCN", 0.9, (0, 0, 60, 30), script="latin"),
        OCRLine("285473403197", 0.9, (100, 2, 300, 28), script="digits"),
    ]
    found = find_fields(lines, (spec,), value_script="geez")
    assert found["id_number"].value == "285473403197"


def test_date_prefers_a_reading_that_parses_fully():
    from src.extraction.dates import DATE_PATTERN, parse_ethiopian_date

    spec = FieldSpec(
        "date_of_birth",
        ("የትውልድ ቀን",),
        value_pattern=rf"{DATE_PATTERN}|\b\d{{4}}\b",
        prefer=lambda text: parse_ethiopian_date(text) is not None,
    )
    lines = [
        OCRLine("የትውልድ ቀን", 0.9, (440, 488, 610, 506), script="geez"),
        # Surya garbles the date; Tesseract's Amharic reading keeps it.
        OCRLine(
            "01/oonn/1984",
            0.9,
            (440, 508, 590, 528),
            alt_texts=("ዐ፤1/መስከ/1984",),
            script="geez",
        ),
    ]
    assert find_fields(lines, (spec,))["date_of_birth"].value == "1/መስከ/1984"


def test_date_falls_back_to_the_first_value_when_none_parses():
    spec = FieldSpec(
        "date_of_birth",
        ("Guy. Dhal.",),
        value_pattern=r"\b\d{4}\b",
        prefer=lambda text: False,
    )
    lines = [OCRLine("Guy. Dhal.:- 1996", 0.9, (0, 0, 300, 30), script="latin")]
    assert find_fields(lines, (spec,))["date_of_birth"].value == "1996"
