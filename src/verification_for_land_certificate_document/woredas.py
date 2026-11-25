"""Check an extracted woreda against a list of known Ethiopian woredas.

The list lives in data/woredas.csv with columns woreda, zone, region and an
optional woreda_am (Amharic spelling). Without the file, no woreda is checked.
"""

import csv
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from rapidfuzz import fuzz

WOREDA_LIST = Path(__file__).resolve().parent / "data" / "woredas.csv"
MATCH_THRESHOLD = 85
# Short keys match too many real names by accident, so they must match exactly.
MIN_FUZZY_KEY_LENGTH = 5
# Same consonants with different vowels (Oromo "Shaashamannee" vs "Shashemene",
# or a misread Ge'ez vowel) counts as a match if enough consonants agree.
SKELETON_SCORE = 90
MIN_SKELETON_LENGTH = 3

_ETHIOPIC = re.compile(r"[ሀ-፿]")
# Latin consonant for each row of 8 Ge'ez syllables, in Unicode order from U+1200.
_ROWS = (
    "h l h m s r s sh q q q q b v t ch h h n ny _ k k h h w _ z zh y d d j g g ng "
    "t ch p ts ts f p"
).split()
_VOWELS = ("e", "u", "i", "a", "e", "", "o", "wa")


@dataclass(frozen=True)
class Woreda:
    name: str
    zone: str
    region: str
    name_am: str = ""


def transliterate(text: str) -> str:
    """Rough Ge'ez -> Latin, only so a Ge'ez woreda can be compared with English
    names. Not used for person names, which must match in their own script."""
    out = []
    for c in text:
        offset = ord(c) - 0x1200
        if 0 <= offset < len(_ROWS) * 8:
            consonant, order = _ROWS[offset // 8], offset % 8
            vowel = "a" if consonant == "_" and order == 0 else _VOWELS[order]
            out.append(("" if consonant == "_" else consonant) + vowel)
        else:
            out.append(c)
    return "".join(out)


def _key(text: str) -> str:
    """Lowercase letters only, doubled letters collapsed (Oromo 'Lumee' -> 'lume')."""
    letters = re.sub(r"[^a-z]", "", text.lower())
    return re.sub(r"(.)\1+", r"\1", letters)


def _skeleton(key: str) -> str:
    return re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiou]", "", key))


@cache
def load_woredas(path: Path = WOREDA_LIST) -> tuple[Woreda, ...]:
    if not path.exists():
        return ()
    with open(path, encoding="utf-8-sig", newline="") as f:
        return tuple(
            Woreda(
                name=row["woreda"].strip(),
                zone=row.get("zone", "").strip(),
                region=row.get("region", "").strip(),
                name_am=(row.get("woreda_am") or "").strip(),
            )
            for row in csv.DictReader(f)
            if row.get("woreda", "").strip()
        )


def _score(value: str, woreda: Woreda) -> float:
    if _ETHIOPIC.search(value) and woreda.name_am:
        return fuzz.ratio(value.replace(" ", ""), woreda.name_am.replace(" ", ""))
    value_key = _key(transliterate(value))
    name_key = _key(woreda.name)
    if not value_key or not name_key:
        return 0.0
    if min(len(value_key), len(name_key)) < MIN_FUZZY_KEY_LENGTH:
        return 100.0 if value_key == name_key else 0.0
    score = fuzz.ratio(value_key, name_key)
    skeleton = _skeleton(value_key)
    if len(skeleton) >= MIN_SKELETON_LENGTH and skeleton == _skeleton(name_key):
        score = max(score, SKELETON_SCORE)
    return score


def match_woreda(
    value: str, woredas: tuple[Woreda, ...]
) -> tuple[Woreda, float] | None:
    """Best-matching known woreda at or above MATCH_THRESHOLD, else None."""
    best = max(
        ((w, _score(value, w)) for w in woredas), key=lambda m: m[1], default=None
    )
    if best is None or best[1] < MATCH_THRESHOLD:
        return None
    return best
