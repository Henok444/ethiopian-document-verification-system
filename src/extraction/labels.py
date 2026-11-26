"""Printed label wording per document and language, used when cropping automatically.

Extend the label tuples as new layouts appear. Fields with latin_value=True are
written in Latin letters or digits even on Amharic documents, so their value
lines are also read with the English recognizer.
"""

from src.cv.templates import Document
from src.extraction.dates import DATE_PATTERN, ENGLISH_DATE_PATTERN
from src.extraction.field_finder import FieldSpec
from src.extraction.parsers import (
    AREA_PATTERN,
    ID_NUMBER_PATTERN,
    PARCEL_ID_PATTERN,
    STRICT_PARCEL_ID_PATTERN,
)
from src.ocr.engines import Language

# Number values grab any nearby number, so their labels must match more closely.
NUMBER_LABEL_SCORE = 90
YEAR_PATTERN = r"\b\d{4}\b"


def _number(name, labels, pattern, latin_value=True, **kwargs) -> FieldSpec:
    return FieldSpec(
        name,
        labels,
        value_pattern=pattern,
        latin_value=latin_value,
        min_label_score=NUMBER_LABEL_SCORE,
        **kwargs,
    )


ID_CARD_LABELS = {
    Language.AMHARIC: (
        FieldSpec("name", ("ስም ከነአያት", "ሙሉ ስም", "አቶ/ወ/ሮ"), max_words=3),
        FieldSpec("sex", ("ፆታ", "ጾታ"), max_words=1),
        _number(
            "date_of_birth", ("የትውልድ ዘመን", "የትውልድ ቀን"), f"{DATE_PATTERN}|{YEAR_PATTERN}"
        ),
        _number("id_number", ("የመታወቂያ ቁጥር",), ID_NUMBER_PATTERN),
        _number("issue_date", ("መታወቂያው የተሰጠበት ቀን", "የተሰጠበት ቀን"), DATE_PATTERN),
        _number("expiry_date", ("የሚያበቃበት ቀን",), DATE_PATTERN),
    ),
    Language.AFAAN_OROMO: (
        FieldSpec("name", ("Maqaa Guutuu",), max_words=3),
        FieldSpec("sex", ("Saala",), max_words=1),
        _number(
            "date_of_birth",
            ("Guy. Dhal.",),
            f"{DATE_PATTERN}|{YEAR_PATTERN}",
            latin_value=False,
        ),
        _number("id_number", ("Lakk.W.Ee", "Lakk. W. Ee"), ID_NUMBER_PATTERN, False),
        _number("issue_date", ("Guyyaa Kenname",), DATE_PATTERN, False),
    ),
    Language.ENGLISH: (
        FieldSpec("name", ("Full Name", "Name", "Given Name"), max_words=3),
        FieldSpec("sex", ("Sex", "Gender"), max_words=1),
        _number("date_of_birth", ("Date of Birth",), ENGLISH_DATE_PATTERN, False),
        _number("id_number", ("FIN", "FCN", "ID Number"), ID_NUMBER_PATTERN, False),
        _number("issue_date", ("Date of Issue",), ENGLISH_DATE_PATTERN, False),
        _number("expiry_date", ("Date of Expiry",), ENGLISH_DATE_PATTERN, False),
    ),
}

LAND_CERTIFICATE_LABELS = {
    Language.AMHARIC: (
        FieldSpec(
            "landholder_name",
            ("የባለ ይዞታው ስም", "የባለይዞታው/ዋ/ዎች ስም", "የባለ ይዞታ ስም", "አቶ/ወ/ሮ"),
            max_words=3,
        ),
        FieldSpec("region", ("ክልል",), max_words=2),
        FieldSpec("woreda", ("ወረዳ",), max_words=2),
        _number(
            "parcel_id",
            ("የማሳ መለያ ቁጥር", "የይዞታ መለያ ቁጥር"),
            PARCEL_ID_PATTERN,
            fallback_pattern=STRICT_PARCEL_ID_PATTERN,
        ),
        _number("area", ("የማሳ ስፋት", "ስፋት"), AREA_PATTERN),
        _number("issue_date", ("የተሰጠበት ቀን",), DATE_PATTERN),
    ),
    Language.AFAAN_OROMO: (
        FieldSpec(
            "landholder_name",
            (
                "Maqaa Abbaa Qabiyyee",
                "Maqaa Abbaa Qabiyyee/ootaa",
                "Maqaa Qabeessaa",
                "Obbo/Aadde",
            ),
            max_words=3,
        ),
        FieldSpec("region", ("Naannoo",), max_words=2),
        FieldSpec("woreda", ("Aanaa",), max_words=2),
        _number(
            "parcel_id",
            ("Lakkoofsa Addaa Lafaa", "Lakkoofsa Lafaa"),
            PARCEL_ID_PATTERN,
            latin_value=False,
            fallback_pattern=STRICT_PARCEL_ID_PATTERN,
        ),
        _number("area", ("Bal'ina Lafaa", "Bal'ina", "Bali'ina"), AREA_PATTERN, False),
        _number("issue_date", ("Guyyaa Kenname",), DATE_PATTERN, False),
    ),
}

LABELS = {
    Document.ID_CARD: ID_CARD_LABELS,
    Document.LAND_CERTIFICATE: LAND_CERTIFICATE_LABELS,
}


def label_specs(document: Document, language: Language) -> tuple[FieldSpec, ...]:
    """Raises KeyError when no labels exist (e.g. English land certificates)."""
    return LABELS[document][language]
