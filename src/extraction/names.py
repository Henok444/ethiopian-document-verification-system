"""Person names from OCR text."""

import re

from src.extraction.schemas import NameField

MAX_NAME_PARTS = 3  # personal, father's, grandfather's name


def name_from_text(text: str, confidence: float = 1.0) -> NameField | None:
    """Up to 3 name parts from OCR text; None if no name is left.

    Tokens with digits or without letters (OCR noise) are dropped, and fewer
    than 3 parts are accepted (OCR often merges handwritten words).
    """
    words = [
        w
        for w in re.split(r"[\s፡]+", text)
        if any(c.isalpha() for c in w) and not any(c.isdigit() for c in w)
    ][:MAX_NAME_PARTS]
    if not words:
        return None
    return NameField(
        first_name=words[0],
        father_name=words[1] if len(words) > 1 else "",
        grandfather_name=words[2] if len(words) > 2 else None,
        full_name=" ".join(words),
        confidence=confidence,
    )
