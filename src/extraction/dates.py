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


def add_years(ethiopian_date: str, years: int) -> date:
    """Gregorian date `years` Ethiopian years after an Ethiopian DD/MM/YYYY date."""
    day, month, year = (int(p) for p in ethiopian_date.split("/"))
    try:
        return ethiopian_to_gregorian(year + years, month, day)
    except ValueError:  # Pagume 6 only exists in leap years
        return ethiopian_to_gregorian(year + years, month, day - 1)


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


# --- Gregorian dates written in English (Fayda IDs, passports) ----------------------

ENGLISH_MONTHS = (
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
)
_ISO_DATE = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})")
_EN_NAMED_DATE = re.compile(r"(\d{1,2})[\s/\-.,]+([A-Za-z]{3,9})\.?[\s/\-.,]+(\d{2,4})")
ENGLISH_DATE_PATTERN = (
    rf"{_ISO_DATE.pattern}|{_EN_NAMED_DATE.pattern}|{NUMERIC_DATE.pattern}"
)
# Two-digit years up to this many years ahead are this century (expiry "28" ->
# 2028); older ones are last century (birth "84" -> 1984).
TWO_DIGIT_YEAR_WINDOW = 20


def _full_year(year: int, today: date) -> int:
    if year >= 100:
        return year
    pivot = today.year % 100 + TWO_DIGIT_YEAR_WINDOW
    return (today.year // 100) * 100 + year - (100 if year > pivot else 0)


def parse_english_date(
    raw_text: str, confidence: float = 1.0, today: date | None = None
) -> DateField | None:
    """First valid Gregorian date: 2030-11-17, 26 JUN 84, 11/Sep/1991, 17/11/2030."""
    today = today or date.today()
    candidates = [
        (int(m[3]), int(m[2]), int(m[1])) for m in _ISO_DATE.finditer(raw_text)
    ]
    for m in _EN_NAMED_DATE.finditer(raw_text):
        match = process.extractOne(
            m[2].lower()[:3], ENGLISH_MONTHS, scorer=fuzz.ratio, score_cutoff=66
        )
        if match:
            candidates.append(
                (int(m[1]), ENGLISH_MONTHS.index(match[0]) + 1, int(m[3]))
            )
    candidates += [
        (int(m[1]), int(m[2]), int(m[3])) for m in NUMERIC_DATE.finditer(raw_text)
    ]

    for day, month, year in candidates:
        try:
            parsed = date(_full_year(year, today), month, day)
        except ValueError:
            continue
        return DateField(raw_text, parsed.isoformat(), None, confidence)
    return None


def parse_date(
    raw_text: str, ethiopian: bool, confidence: float = 1.0
) -> DateField | None:
    """Ethiopian-calendar documents may still carry Gregorian dates, so fall back."""
    if ethiopian:
        return parse_ethiopian_date(raw_text, confidence) or parse_english_date(
            raw_text, confidence
        )
    return parse_english_date(raw_text, confidence)
