"""Kebele ID card field labels per language, read with the line-based pipeline."""

from src.extraction_for_land_certificate_document.ethiopian_date import DATE_PATTERN
from src.extraction_for_land_certificate_document.field_finder import FieldSpec
from src.extraction_for_land_certificate_document.fields import NUMBER_LABEL_SCORE
from src.ocr_for_land_certificate_document.reader import Language

# Kebele ID numbers seen: 441/2016, 1866/2017, 1022/2017 (number / Ethiopian year).
KEBELE_ID_NUMBER_PATTERN = r"\d{1,6}\s*/\s*\d{4}"
YEAR_PATTERN = r"\b\d{4}\b"

AMHARIC_ID_FIELDS = (
    FieldSpec("full_name", ("ስም ከነአያት", "ሙሉ ስም", "አቶ/ወ/ሮ"), max_words=3),
    FieldSpec("sex", ("ፆታ", "ጾታ"), max_words=1),
    FieldSpec(
        "date_of_birth",
        ("የትውልድ ዘመን", "የትውልድ ቀን"),
        value_pattern=rf"{DATE_PATTERN}|{YEAR_PATTERN}",
        latin_value=True,
        min_label_score=NUMBER_LABEL_SCORE,
    ),
    FieldSpec(
        "id_number",
        ("የመታወቂያ ቁጥር",),
        value_pattern=KEBELE_ID_NUMBER_PATTERN,
        latin_value=True,
        min_label_score=NUMBER_LABEL_SCORE,
    ),
    FieldSpec(
        "issue_date",
        ("መታወቂያው የተሰጠበት ቀን", "የተሰጠበት ቀን"),
        value_pattern=DATE_PATTERN,
        latin_value=True,
        min_label_score=NUMBER_LABEL_SCORE,
    ),
)

AFAAN_OROMO_ID_FIELDS = (
    FieldSpec("full_name", ("Maqaa Guutuu",), max_words=3),
    FieldSpec("sex", ("Saala",), max_words=1),
    FieldSpec(
        "date_of_birth",
        ("Guy. Dhal.",),
        value_pattern=rf"{DATE_PATTERN}|{YEAR_PATTERN}",
        min_label_score=NUMBER_LABEL_SCORE,
    ),
    FieldSpec(
        "id_number",
        ("Lakk.W.Ee", "Lakk. W. Ee"),
        value_pattern=KEBELE_ID_NUMBER_PATTERN,
        min_label_score=NUMBER_LABEL_SCORE,
    ),
    FieldSpec(
        "issue_date",
        ("Guyyaa Kenname",),
        value_pattern=DATE_PATTERN,
        min_label_score=NUMBER_LABEL_SCORE,
    ),
)

ID_CARD_FIELDS = {
    Language.AMHARIC: AMHARIC_ID_FIELDS,
    Language.AFAAN_OROMO: AFAAN_OROMO_ID_FIELDS,
}

# Sex values as written on cards, mapped to the GenderField values.
SEX_VALUES = {
    "ወንድ": "male",
    "ሴት": "female",
    "dhiira": "male",
    "dhalaa": "female",
    "dubartii": "female",
}
