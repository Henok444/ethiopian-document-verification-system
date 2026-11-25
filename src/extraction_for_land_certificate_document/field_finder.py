"""Find named fields among unlabeled OCR lines by fuzzy-matching their labels."""

import re
from dataclasses import dataclass

from rapidfuzz import fuzz

from src.ocr_for_land_certificate_document.reader import OCRLine

LABEL_MATCH_THRESHOLD = 80
MIN_VALUE_CHARS = 2
_IGNORED = set("፡።፣፤፥፦፧:;/\\.,-_()'\"’")
_LEADING_SEPARATORS = " \t፡።፣፤፥፦:;/\\-.,_"
_WORD_SPLIT = re.compile(r"[\s፡]+")


@dataclass(frozen=True)
class FieldSpec:
    name: str
    labels: tuple[str, ...]
    value_pattern: str | None = None  # only the regex match is kept as the value
    max_words: int | None = None


@dataclass
class FoundField:
    name: str
    value: str
    confidence: float
    label_score: float
    line_index: int


def _normalize(text: str) -> tuple[str, list[int]]:
    """Lowercase and drop spaces/punctuation, keeping each char's original index."""
    chars, index = [], []
    for i, c in enumerate(text):
        if c.isspace() or c in _IGNORED:
            continue
        chars.append(c.lower())
        index.append(i)
    return "".join(chars), index


def _match_label(label: str, text: str) -> tuple[float, int]:
    """Score how well the label appears in the text and where the label ends."""
    label_norm, _ = _normalize(label)
    text_norm, index = _normalize(text)
    if not label_norm or not text_norm:
        return 0.0, 0
    if len(label_norm) > len(text_norm):
        return fuzz.ratio(label_norm, text_norm), len(text)
    alignment = fuzz.partial_ratio_alignment(label_norm, text_norm)
    end = index[alignment.dest_end - 1] + 1 if alignment.dest_end else 0
    return alignment.score, end


def _clean_value(text: str, spec: FieldSpec) -> str | None:
    value = text.strip().lstrip(_LEADING_SEPARATORS).strip()
    if spec.value_pattern:
        match = re.search(spec.value_pattern, value)
        value = match[0] if match else ""
    if spec.max_words:
        words = [w for w in _WORD_SPLIT.split(value) if w]
        value = " ".join(words[: spec.max_words])
    return value if len(value) >= MIN_VALUE_CHARS else None


def _right_of(lines: list[OCRLine], i: int) -> int | None:
    x1, y1, x2, y2 = lines[i].bbox
    candidates = [
        j
        for j, ln in enumerate(lines)
        if j != i and y1 <= (ln.bbox[1] + ln.bbox[3]) / 2 <= y2 and ln.bbox[0] >= x2 - 5
    ]
    return min(candidates, key=lambda j: lines[j].bbox[0], default=None)


def _below(lines: list[OCRLine], i: int) -> int | None:
    x1, y1, x2, y2 = lines[i].bbox
    height = y2 - y1
    candidates = [
        j
        for j, ln in enumerate(lines)
        if j != i
        and ln.bbox[1] >= y1 + height / 2
        and ln.bbox[1] - y2 <= 2 * height
        and min(x2, ln.bbox[2]) > max(x1, ln.bbox[0])
    ]
    return min(candidates, key=lambda j: lines[j].bbox[1], default=None)


def _find(lines: list[OCRLine], spec: FieldSpec) -> FoundField | None:
    scored = []
    for i, line in enumerate(lines):
        best = max(
            (_match_label(label, line.text) for label in spec.labels), default=(0, 0)
        )
        if best[0] >= LABEL_MATCH_THRESHOLD:
            scored.append((best[0], i, best[1]))

    for score, i, label_end in sorted(scored, reverse=True):
        options = [(i, lines[i].text[label_end:])]
        for j in (_right_of(lines, i), _below(lines, i)):
            if j is not None:
                options.append((j, lines[j].text))
        for j, text in options:
            value = _clean_value(text, spec)
            if value:
                return FoundField(
                    name=spec.name,
                    value=value,
                    confidence=lines[j].confidence * score / 100,
                    label_score=score,
                    line_index=j,
                )
    return None


def find_fields(
    lines: list[OCRLine], specs: tuple[FieldSpec, ...]
) -> dict[str, FoundField]:
    found = {}
    for spec in specs:
        field = _find(lines, spec)
        if field is not None:
            found[spec.name] = field
    return found
