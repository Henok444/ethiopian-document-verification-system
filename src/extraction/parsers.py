"""Turn the OCR text of one field into its value."""

import re

from rapidfuzz import fuzz, process

from src.extraction.schemas import GenderField, IDField

SEX_VALUES = {
    "male": "male",
    "female": "female",
    "m": "male",
    "f": "female",
    "ወንድ": "male",
    "ሴት": "female",
    "dhiira": "male",
    "dhalaa": "female",
    "dubartii": "female",
}
SEX_MATCH_THRESHOLD = 75

FAYDA_FIN = re.compile(r"\d{12}")  # Fayda national ID number
KEBELE_ID_NUMBER = re.compile(r"\d{1,6}\s*/\s*\d{4}")  # e.g. 441/2016
ID_NUMBER_PATTERN = rf"{KEBELE_ID_NUMBER.pattern}|\d[\d\s-]{{10,}}\d|\d{{2,}}"
PARCEL_ID_PATTERN = r"[A-Za-z0-9][A-Za-z0-9/\-]{2,}"
# Region code then at least three slash-separated parts, e.g. AM/CC/49/29/1308/4.
STRICT_PARCEL_ID_PATTERN = r"\b[A-Z]{2}(?:/[A-Z0-9]+){3,}\b"
AREA_PATTERN = r"\d+(?:[.,]\d+)?"
MAX_PLACE_WORDS = 2


def parse_sex(text: str, confidence: float = 1.0) -> GenderField:
    """Exact word first; otherwise the closest word (OCR often cuts "Dhiira" short)."""
    words = [w for w in re.split(r"[\s፡/:\-]+", text.strip().lower()) if w]
    for word in words:
        if word in SEX_VALUES:
            return GenderField(SEX_VALUES[word], confidence)
    matches = [
        match
        for word in words
        if len(word) >= 3
        and (
            match := process.extractOne(
                word,
                SEX_VALUES.keys(),
                scorer=fuzz.ratio,
                score_cutoff=SEX_MATCH_THRESHOLD,
            )
        )
    ]
    best = max(matches, key=lambda m: m[1], default=None)
    return GenderField(SEX_VALUES[best[0]] if best else None, confidence)


def parse_id_number(text: str, confidence: float = 1.0) -> IDField | None:
    """A Fayda FIN (12 digits, spaces/dashes allowed) or a Kebele NUMBER/YEAR."""
    digits = re.sub(r"[\s-]", "", text)
    if fin := FAYDA_FIN.search(digits):
        return IDField(fin[0], "fayda_fin", confidence)
    if kebele := KEBELE_ID_NUMBER.search(text):
        return IDField(re.sub(r"\s", "", kebele[0]), "kebele", confidence)
    if other := re.search(r"\d{2,}", text):
        return IDField(other[0], "other", confidence)
    return None


def first_match(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text)
    return match[0] if match else None


def place_name(text: str) -> str | None:
    """Region / woreda / zone: the first words, without label punctuation."""
    words = [w for w in re.split(r"[\s፡:]+", text.strip(" :-")) if w]
    return " ".join(words[:MAX_PLACE_WORDS]) or None
