"""Run the line-based pipeline and save every stage's output for inspection.

Usage:
    python experiment/run_land_pipeline.py IMG --language amharic
    python experiment/run_land_pipeline.py IMG --language afaan_oromo --out DIR
    python experiment/run_land_pipeline.py IMG --language amharic --document id

Writes to DIR (default data/debug_land/<image name>/):
    00_input.png, 01_lines.png, lines/  line detection
    02_ocr.csv                          every line: kept/dropped, both readings
    03_fields.json                      each field with its label and value line
    03_latin_rereads.csv                English re-reads of number/code lines
    04_verification.json                rule results
    05_fields.png                       label (blue) and value (green) lines
"""

import argparse
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.cv_for_land_certificate_document import segment  # noqa: E402
from src.extraction_for_land_certificate_document import (  # noqa: E402
    extract_id_card,
    extract_land_certificate,
)
from src.ocr_for_land_certificate_document import (  # noqa: E402
    LandCertificateOCR,
    Language,
)
from src.verification.kebele_id import verify_kebele_id  # noqa: E402
from src.verification_for_land_certificate_document import (  # noqa: E402
    verify_land_certificate,
)


def draw_fields(image, ocr_lines, fields, path: Path) -> None:
    vis = image.copy()
    for name, f in fields.items():
        boxes = [(f.line_index, (0, 170, 0))]
        if f.label_line_index is not None and f.label_line_index != f.line_index:
            boxes.insert(0, (f.label_line_index, (255, 0, 0)))
        for index, color in boxes:
            x1, y1, x2, y2 = ocr_lines[index].bbox
            cv2.rectangle(vis, (x1, y1), (x2, y2), color, 2)
            cv2.putText(
                vis,
                name,
                (x1, max(y1 - 3, 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                color,
                1,
            )
    cv2.imwrite(str(path), vis)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument(
        "--language", required=True, choices=[lang.value for lang in Language]
    )
    parser.add_argument("--document", choices=["land", "id"], default="land")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    language = Language(args.language)
    out = args.out or ROOT / "data" / "debug_land" / args.image.stem
    image = cv2.imread(str(args.image))
    if image is None:
        sys.exit(f"Could not read {args.image}")

    print(f"=== 1. line detection -> {out}/01_lines.png, lines/")
    lines = segment(image, debug_dir=out)
    print(f"{len(lines)} lines detected")

    print(f"\n=== 2. OCR ({language.value}) -> {out}/02_ocr.csv")
    reader = LandCertificateOCR()
    ocr_lines = reader.read(lines, language, debug_dir=out)
    print(f"{len(ocr_lines)} of {len(lines)} lines kept")
    for line in ocr_lines:
        alt = f"   | tesseract: {line.alt_text}" if line.alt_text else ""
        print(f"  line_{line.line_id:03d}  {line.confidence:.2f}  {line.text}{alt}")

    print(f"\n=== 3. field extraction ({args.document}) -> {out}/03_fields.json")
    extract = extract_id_card if args.document == "id" else extract_land_certificate
    doc = extract(ocr_lines, language, reread_latin=reader.reread_latin, debug_dir=out)
    for name, f in doc.raw_fields.items():
        label = (
            f"line_{ocr_lines[f.label_line_index].line_id:03d}"
            if f.label_line_index is not None
            else "pattern only"
        )
        print(
            f"  {name:16s} {f.value!r}  conf={f.confidence:.2f}  "
            f"label={label} (score {f.label_score:.0f})  "
            f"value=line_{ocr_lines[f.line_index].line_id:03d}"
        )
    print(f"  issue date parsed: {doc.date_of_issue}")
    if args.document == "id":
        print(f"  name: {doc.name and doc.name.full_name}")
        print(f"  sex: {doc.sex and doc.sex.gender}")
        print(f"  date of birth: {doc.date_of_birth}")
        print(f"  id number: {doc.id_number}")
    else:
        print(
            f"  additional landholders: {[h.full_name for h in doc.additional_names]}"
        )
    draw_fields(image, ocr_lines, doc.raw_fields, out / "05_fields.png")

    print(f"\n=== 4. verification -> {out}/04_verification.json")
    verify = verify_kebele_id if args.document == "id" else verify_land_certificate
    result = verify(doc, debug_dir=out)
    print(f"STATUS: {result.status.value}")
    for rule in result.rule_results:
        print(
            f"  {rule.rule_name:16s} {rule.status.value:12s} {rule.message}"
            f" | {rule.found_value}"
        )
    print(f"\nAll stage outputs are in {out}")


if __name__ == "__main__":
    main()
