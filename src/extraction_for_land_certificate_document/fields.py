"""Land certificate field labels per language; extend them as new layouts appear."""

from src.extraction_for_land_certificate_document.ethiopian_date import DATE_PATTERN
from src.extraction_for_land_certificate_document.field_finder import FieldSpec
from src.ocr_for_land_certificate_document.reader import Language

PARCEL_ID_PATTERN = r"[A-Za-z0-9][A-Za-z0-9/\-]{2,}"
AREA_PATTERN = r"\d+(?:[.,]\d+)?"

AMHARIC_FIELDS = (
    FieldSpec(
        "landholder_name",
        ("የባለ ይዞታው ስም", "የባለይዞታው/ዋ/ዎች ስም", "የባለ ይዞታ ስም", "አቶ/ወ/ሮ"),
        max_words=3,
    ),
    FieldSpec("region", ("ክልል",), max_words=2),
    FieldSpec("zone", ("ዞን",), max_words=2),
    FieldSpec("woreda", ("ወረዳ",), max_words=2),
    FieldSpec("kebele", ("ቀበሌ",), max_words=2),
    FieldSpec(
        "parcel_id",
        ("የማሳ መለያ ቁጥር", "የይዞታ መለያ ቁጥር"),
        value_pattern=PARCEL_ID_PATTERN,
    ),
    FieldSpec("area", ("የማሳ ስፋት", "ስፋት"), value_pattern=AREA_PATTERN),
    FieldSpec("issue_date", ("የተሰጠበት ቀን",), value_pattern=DATE_PATTERN),
)

AFAAN_OROMO_FIELDS = (
    FieldSpec(
        "landholder_name",
        ("Maqaa Abbaa Qabiyyee", "Maqaa Qabeessaa", "Obbo/Aadde"),
        max_words=3,
    ),
    FieldSpec("region", ("Naannoo",), max_words=2),
    FieldSpec("zone", ("Godina",), max_words=2),
    FieldSpec("woreda", ("Aanaa",), max_words=2),
    FieldSpec("kebele", ("Ganda",), max_words=2),
    FieldSpec(
        "parcel_id",
        ("Lakkoofsa Addaa Lafaa", "Lakkoofsa Lafaa"),
        value_pattern=PARCEL_ID_PATTERN,
    ),
    FieldSpec("area", ("Bal'ina Lafaa", "Bal'ina"), value_pattern=AREA_PATTERN),
    FieldSpec("issue_date", ("Guyyaa Kenname",), value_pattern=DATE_PATTERN),
)

LAND_CERTIFICATE_FIELDS = {
    Language.AMHARIC: AMHARIC_FIELDS,
    Language.AFAAN_OROMO: AFAAN_OROMO_FIELDS,
}
