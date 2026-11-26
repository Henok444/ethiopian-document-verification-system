"""Printed label wording per document and language, used when cropping automatically.

Extend the label tuples as new layouts appear. Fields with latin_value=True are
written in Latin letters or digits even on Amharic documents, so their value
lines are also read with the English recognizer.
"""

from src.cv.templates import Document
from src.extraction.dates import (
    DATE_PATTERN,
    ENGLISH_DATE_PATTERN,
    parse_english_date,
    parse_ethiopian_date,
)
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


def _is_full_date(text: str) -> bool:
    return (parse_ethiopian_date(text) or parse_english_date(text)) is not None


def _date(name, labels, pattern, latin_value=True, **kwargs) -> FieldSpec:
    """A date prefers a reading that parses fully over one giving just the year."""
    return _number(name, labels, pattern, latin_value, prefer=_is_full_date, **kwargs)


def _number(name, labels, pattern, latin_value=True, **kwargs) -> FieldSpec:
    return FieldSpec(
        name,
        labels,
        value_pattern=pattern,
        latin_value=latin_value,
        min_label_score=NUMBER_LABEL_SCORE,
        **kwargs,
    )


# English label wording, also printed on bilingual Amharic IDs such as the Fayda
# card ("ሙሉ ስም / First, Middle, Surname"): the English half survives OCR
# errors that make a short Amharic label unrecognisable.
EN_NAME = ("First, Middle, Surname", "Full Name", "Given Name", "Name")
EN_SEX = ("Sex", "Gender")
EN_BIRTH = ("Date of Birth",)
EN_ID_NUMBER = ("FCN", "FIN", "ID Number")
EN_ISSUE = ("Date of Issue",)
EN_EXPIRY = ("Date of Expiry",)

ID_CARD_LABELS = {
    Language.AMHARIC: (
        FieldSpec("name", ("ስም ከነአያት", "ሙሉ ስም", "አቶ/ወ/ሮ", *EN_NAME), max_words=3),
        FieldSpec("sex", ("ፆታ", "ጾታ", *EN_SEX), max_words=1),
        _date(
            "date_of_birth",
            ("የትውልድ ዘመን", "የትውልድ ቀን", *EN_BIRTH),
            f"{DATE_PATTERN}|{YEAR_PATTERN}",
        ),
        _number("id_number", ("የመታወቂያ ቁጥር", *EN_ID_NUMBER), ID_NUMBER_PATTERN),
        _date(
            "issue_date",
            ("መታወቂያው የተሰጠበት ቀን", "የተሰጠበት ቀን", *EN_ISSUE),
            DATE_PATTERN,
        ),
        _date("expiry_date", ("የሚያበቃበት ቀን", *EN_EXPIRY), DATE_PATTERN),
    ),
    Language.AFAAN_OROMO: (
        FieldSpec("name", ("Maqaa Guutuu",), max_words=3),
        FieldSpec("sex", ("Saala",), max_words=1),
        _date(
            "date_of_birth",
            ("Guy. Dhal.",),
            f"{DATE_PATTERN}|{YEAR_PATTERN}",
            latin_value=False,
        ),
        _number("id_number", ("Lakk.W.Ee", "Lakk. W. Ee"), ID_NUMBER_PATTERN, False),
        _date("issue_date", ("Guyyaa Kenname",), DATE_PATTERN, False),
    ),
    Language.ENGLISH: (
        FieldSpec("name", EN_NAME, max_words=3),
        FieldSpec("sex", EN_SEX, max_words=1),
        _date("date_of_birth", EN_BIRTH, ENGLISH_DATE_PATTERN, False),
        _number("id_number", EN_ID_NUMBER, ID_NUMBER_PATTERN, False),
        _date("issue_date", EN_ISSUE, ENGLISH_DATE_PATTERN, False),
        _date("expiry_date", EN_EXPIRY, ENGLISH_DATE_PATTERN, False),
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
        _date("issue_date", ("የተሰጠበት ቀን",), DATE_PATTERN),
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
        _date("issue_date", ("Guyyaa Kenname",), DATE_PATTERN, False),
    ),
}

LABELS = {
    Document.ID_CARD: ID_CARD_LABELS,
    Document.LAND_CERTIFICATE: LAND_CERTIFICATE_LABELS,
}


def label_specs(document: Document, language: Language) -> tuple[FieldSpec, ...]:
    """Raises KeyError when no labels exist (e.g. English land certificates)."""
    return LABELS[document][language]
