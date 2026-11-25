"""Find named fields among unlabeled OCR lines by fuzzy-matching their labels."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from rapidfuzz import fuzz

from src.ocr_for_land_certificate_document.reader import OCRLine

LABEL_MATCH_THRESHOLD = 80
MIN_VALUE_CHARS = 2
MAX_RIGHT_GAP_IN_LINE_HEIGHTS = 4
ROW_JOIN_GAP_IN_LINE_HEIGHTS = 2
LABEL_TIE_MARGIN = 5
_ETHIOPIC_SYLLABLES = range(0x1200, 0x135B)
_IGNORED = set("፡።፣፤፥፦፧:;/\\.,-_()'\"’")
_LEADING_SEPARATORS = " \t፡።፣፤፥፦:;/\\-.,_"
_WORD_SPLIT = re.compile(r"[\s፡]+")


@dataclass(frozen=True)
class FieldSpec:
    name: str
    labels: tuple[str, ...]
    value_pattern: str | None = None  # only the regex match is kept as the value
    max_words: int | None = None
    latin_value: bool = False  # value is Latin/digits even on an Amharic certificate
    min_label_score: float = LABEL_MATCH_THRESHOLD
    fallback_pattern: str | None = None  # searched on every line if no label is found


@dataclass
class FoundField:
    name: str
    value: str
    confidence: float
    label_score: float
    line_index: int  # value line, an index into the OCR lines
    label_line_index: int | None = None  # None when found by fallback_pattern


def _base_consonant(c: str) -> str:
    """Map a Ge'ez syllable to its first-order form (each consonant has 8 slots)."""
    cp = ord(c)
    if cp in _ETHIOPIC_SYLLABLES:
        return chr(0x1200 + (cp - 0x1200) // 8 * 8)
    return c.lower()


def _normalize(text: str) -> tuple[str, list[int]]:
    """Drop spaces/punctuation and vowel marks, keeping each char's original index."""
    chars, index = [], []
    for i, c in enumerate(text):
        if c.isspace() or c in _IGNORED:
            continue
        chars.append(_base_consonant(c))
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
    max_gap = MAX_RIGHT_GAP_IN_LINE_HEIGHTS * (y2 - y1)
    candidates = [
        j
        for j, ln in enumerate(lines)
        if j != i
        and y1 <= (ln.bbox[1] + ln.bbox[3]) / 2 <= y2
        and x2 - 5 <= ln.bbox[0] <= x2 + max_gap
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


def _row_group(lines: list[OCRLine], j: int, exclude: int) -> list[int]:
    """Line j plus the boxes continuing it on the same row; docTR can split a line."""
    group = [j]
    while True:
        x1, y1, x2, y2 = lines[group[-1]].bbox
        max_gap = ROW_JOIN_GAP_IN_LINE_HEIGHTS * (y2 - y1)
        following = [
            k
            for k, ln in enumerate(lines)
            if k not in group
            and k != exclude
            and y1 <= (ln.bbox[1] + ln.bbox[3]) / 2 <= y2
            and x1 < ln.bbox[0] <= x2 + max_gap
        ]
        if not following:
            return group
        group.append(min(following, key=lambda k: lines[k].bbox[0]))


def _best_label_match(line: OCRLine, spec: FieldSpec) -> tuple[float, int, str]:
    """Among near-equal label scores, prefer the match reaching furthest into the line.

    Partial matching favours short labels, so "Maqaa Abbaa Qabiyyee" would beat
    "Maqaa Abbaa Qabiyyee/ootaa" and leave "/ootaa" behind as the value.
    """
    matches = [
        (*_match_label(label, text), text)
        for label in spec.labels
        for text in (line.text, line.alt_text)
        if text
    ]
    if not matches:
        return 0.0, 0, ""
    best = max(score for score, _, _ in matches)
    return max(
        (m for m in matches if m[0] >= best - LABEL_TIE_MARGIN),
        key=lambda m: (m[1], m[0]),
    )


def _find(
    lines: list[OCRLine],
    spec: FieldSpec,
    latin_line: Callable[[int], OCRLine] | None,
) -> FoundField | None:
    scored = []
    for i, line in enumerate(lines):
        score, end, text = _best_label_match(line, spec)
        if score >= spec.min_label_score:
            scored.append((score, i, end, text))

    reread = spec.latin_value and latin_line is not None
    for score, i, label_end, label_text in sorted(scored, reverse=True):
        options = [([i], label_text, label_end)] + [
            (_row_group(lines, j, exclude=i), None, 0)
            for j in (_right_of(lines, i), _below(lines, i))
            if j is not None
        ]
        for group, text, start in options:
            if text is None:
                text = " ".join(lines[k].text for k in group)
            readings = [(text[start:], min(lines[k].confidence for k in group))]
            if reread:
                # The re-read text no longer lines up with label_end, so the value
                # pattern searches the whole line.
                latin = [latin_line(k) for k in group]
                readings.insert(
                    0,
                    (
                        " ".join(ln.text for ln in latin),
                        min(ln.confidence for ln in latin),
                    ),
                )
            for reading, confidence in readings:
                value = _clean_value(reading, spec)
                if value:
                    return FoundField(
                        name=spec.name,
                        value=value,
                        confidence=confidence * score / 100,
                        label_score=score,
                        line_index=group[0],
                        label_line_index=i,
                    )

    if spec.fallback_pattern:
        for j, line in enumerate(lines):
            line = latin_line(j) if reread else line
            match = re.search(spec.fallback_pattern, line.text)
            if match:
                return FoundField(
                    name=spec.name,
                    value=match[0],
                    confidence=line.confidence,
                    label_score=0.0,
                    line_index=j,
                )
    return None


def following_rows(
    lines: list[OCRLine],
    found: FoundField,
    stop_labels: tuple[str, ...],
    limit: int,
) -> list[tuple[str, float]]:
    """Text rows listed below a value that sat under its label (e.g. co-holders).

    Stops at a row containing a digit or another field's label.
    """
    if found.label_line_index is None or found.label_line_index == found.line_index:
        return []
    rows: list[tuple[str, float]] = []
    current = found.line_index
    while len(rows) < limit:
        j = _below(lines, current)
        if j is None:
            break
        group = _row_group(lines, j, exclude=found.label_line_index)
        text = " ".join(lines[k].text for k in group)
        is_label = any(
            _match_label(label, text)[0] >= LABEL_MATCH_THRESHOLD
            for label in stop_labels
        )
        if is_label or any(c.isdigit() for c in text):
            break
        rows.append((text, min(lines[k].confidence for k in group)))
        current = j
    return rows


def find_fields(
    lines: list[OCRLine],
    specs: tuple[FieldSpec, ...],
    reread_latin: Callable[[OCRLine], OCRLine] | None = None,
) -> dict[str, FoundField]:
    """Find each spec's value; latin_value specs use reread_latin when given."""
    cache: dict[int, OCRLine] = {}

    def latin_line(j: int) -> OCRLine:
        if j not in cache:
            cache[j] = reread_latin(lines[j])
        return cache[j]

    found = {}
    for spec in specs:
        field = _find(lines, spec, latin_line if reread_latin else None)
        if field is not None:
            found[spec.name] = field
    return found
