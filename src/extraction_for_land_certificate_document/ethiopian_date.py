"""Parse Ethiopian-calendar dates (numeric or Amharic/Oromo month names)."""

import re
from datetime import date

from rapidfuzz import fuzz, process

from src.extraction.schemas import DateField

_AMETE_MIHRET_JDN_OFFSET = 1723856
_JDN_TO_ORDINAL = 1721425

MONTHS = {
    "መስከረም": 1,
    "ጥቅምት": 2,
    "ኅዳር": 3,
    "ህዳር": 3,
    "ሕዳር": 3,
    "ታኅሣሥ": 4,
    "ታህሳስ": 4,
    "ታሕሳስ": 4,
    "ጥር": 5,
    "የካቲት": 6,
    "መጋቢት": 7,
    "ሚያዝያ": 8,
    "ሚያዚያ": 8,
    "ግንቦት": 9,
    "ሰኔ": 10,
    "ሐምሌ": 11,
    "ሃምሌ": 11,
    "ሀምሌ": 11,
    "ነሐሴ": 12,
    "ነሃሴ": 12,
    "ነሀሴ": 12,
    "ጳጉሜ": 13,
    "ጳጉሜን": 13,
    "fulbaana": 1,
    "onkololeessa": 2,
    "sadaasa": 3,
    "muddee": 4,
    "amajjii": 5,
    "guraandhala": 6,
    "bitootessa": 7,
    "ebla": 8,
    "caamsaa": 9,
    "waxabajjii": 10,
    "adoolessa": 11,
    "hagayya": 12,
    "qaammee": 13,
}

_SEP = r"\s*[/\-.፡]\s*"
NUMERIC_DATE = re.compile(rf"(\d{{1,2}}){_SEP}(\d{{1,2}}){_SEP}(\d{{4}})")
NAMED_DATE = re.compile(r"(\d{1,2})[\s/\-.፡]+([^\d\s/\-.፡]+)[\s/\-.፡]+(\d{4})")
DATE_PATTERN = rf"{NUMERIC_DATE.pattern}|{NAMED_DATE.pattern}"
MONTH_MATCH_THRESHOLD = 75


def ethiopian_to_gregorian(year: int, month: int, day: int) -> date:
    if not 1 <= month <= 13:
        raise ValueError(f"Ethiopian month must be 1-13, got {month}")
    last_day = 30 if month <= 12 else (6 if year % 4 == 3 else 5)
    if not 1 <= day <= last_day:
        raise ValueError(f"Day {day} is out of range for Ethiopian month {month}")
    jdn = (
        _AMETE_MIHRET_JDN_OFFSET
        + 365
        + 365 * (year - 1)
        + year // 4
        + 30 * month
        + day
        - 31
    )
    return date.fromordinal(jdn - _JDN_TO_ORDINAL)


def _month_number(name: str) -> int | None:
    key = name.strip().lower()
    if key in MONTHS:
        return MONTHS[key]
    match = process.extractOne(
        key, MONTHS.keys(), scorer=fuzz.ratio, score_cutoff=MONTH_MATCH_THRESHOLD
    )
    return MONTHS[match[0]] if match else None


def parse_ethiopian_date(raw_text: str, confidence: float = 1.0) -> DateField | None:
    """Return the first valid Ethiopian date in the text (day/month/year order)."""
    candidates = [
        (int(m[1]), int(m[2]), int(m[3])) for m in NUMERIC_DATE.finditer(raw_text)
    ]
    for m in NAMED_DATE.finditer(raw_text):
        month = _month_number(m[2])
        if month is not None:
            candidates.append((int(m[1]), month, int(m[3])))

    for day, month, year in candidates:
        try:
            gregorian = ethiopian_to_gregorian(year, month, day)
        except ValueError:
            continue
        return DateField(
            raw_text=raw_text,
            gregorian_date=gregorian.isoformat(),
            ethiopian_date=f"{day:02d}/{month:02d}/{year:04d}",
            confidence=confidence,
        )
    return None
