"""Read land certificate lines with one recognizer chosen by the document's language."""

import csv
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import numpy as np

from src.cv_for_land_certificate_document.line_detector import TextLine
from src.ocr.base import BaseOCR
from src.ocr.ensemble import EnsembleOCR
from src.ocr.tesseract_backend import TesseractOCR

# Real lines measured at most ~8 characters per unit of crop aspect (width/height);
# Surya's invented sentences on blank or noisy crops measured 11.7 and above.
MAX_CHARS_PER_ASPECT = 9.0
MAX_CHARS_SLACK = 4
MIN_LINE_HEIGHT = 8
MIN_LINE_WIDTH = 6


class Language(StrEnum):
    AMHARIC = "amharic"
    AFAAN_OROMO = "afaan_oromo"


# Afaan Oromo is Latin script; no Oromo model is installed, so the English
# Tesseract/Paddle ensemble reads it.
_ENGINE_LANG = {Language.AMHARIC: "amh", Language.AFAAN_OROMO: "eng"}


@dataclass
class OCRLine:
    text: str
    confidence: float
    bbox: tuple[int, int, int, int]
    crop: np.ndarray | None = field(default=None, repr=False, compare=False)
    alt_text: str = ""  # second reading, used only to find labels Surya garbles
    line_id: int = -1  # index of the detected line, matches lines/line_XXX.png


def is_plausible_length(text: str, width: int, height: int) -> bool:
    chars = len(text.replace(" ", ""))
    return chars <= MAX_CHARS_PER_ASPECT * width / height + MAX_CHARS_SLACK


class LandCertificateOCR:
    def __init__(
        self, engine: BaseOCR | None = None, label_engine: BaseOCR | None = None
    ):
        self.engine = engine or EnsembleOCR()
        self.label_engine = label_engine or TesseractOCR()

    def read(
        self,
        lines: list[TextLine],
        language: Language,
        debug_dir: Path | None = None,
    ) -> list[OCRLine]:
        """Recognize every line; drop empty, too-small, and invented-text lines."""
        lang = _ENGINE_LANG[language]
        result, rows = [], []
        for line_id, line in enumerate(lines):
            h, w = line.crop.shape[:2]
            row = {"line_id": line_id, "bbox": line.bbox, "confidence": "", "text": ""}
            rows.append(row)
            if h < MIN_LINE_HEIGHT or w < MIN_LINE_WIDTH:
                row["status"] = "dropped_too_small"
                continue
            ocr = self.engine.recognize(line.crop, lang=lang, psm=7)
            text = ocr.text.strip()
            row.update(text=text, confidence=round(ocr.confidence, 3))
            if not text:
                row["status"] = "dropped_empty"
                continue
            if not is_plausible_length(text, w, h):
                row["status"] = "dropped_invented_text"
                continue
            alt_text = ""
            if language == Language.AMHARIC:
                alt = self.label_engine.recognize(line.crop, lang="amh", psm=7)
                alt_text = alt.text.strip()
            row.update(status="kept", alt_text=alt_text)
            result.append(
                OCRLine(
                    text=text,
                    confidence=ocr.confidence,
                    bbox=line.bbox,
                    crop=line.crop,
                    alt_text=alt_text,
                    line_id=line_id,
                )
            )
        if debug_dir is not None:
            _save_debug(rows, debug_dir)
        return result

    def reread_latin(self, line: OCRLine) -> OCRLine:
        """Re-read a line with the English recognizer, e.g. for digits and codes."""
        if line.crop is None:
            return line
        ocr = self.engine.recognize(line.crop, lang="eng", psm=7)
        return OCRLine(
            text=ocr.text.strip(),
            confidence=ocr.confidence,
            bbox=line.bbox,
            crop=line.crop,
            line_id=line.line_id,
        )


_OCR_COLUMNS = ["line_id", "status", "confidence", "bbox", "text", "alt_text"]


def _save_debug(rows: list[dict], debug_dir: Path) -> None:
    """Write 02_ocr.csv: every detected line, whether it was kept, and both readings."""
    debug_dir.mkdir(parents=True, exist_ok=True)
    # utf-8-sig so Excel shows Ge'ez correctly.
    with open(debug_dir / "02_ocr.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=_OCR_COLUMNS, restval="")
        writer.writeheader()
        writer.writerows(rows)
