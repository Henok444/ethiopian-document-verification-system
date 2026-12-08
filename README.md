# Ethiopian Document Verification System

Reads an ID card and a land certificate, extracts the fields you choose, verifies
each document, and cross-checks them (e.g. the borrower's name against the
registered landholders). Every step is a choice you make per run.

Built for agricultural lending in Ethiopia, where a loan application comes with
phone photos of a Kebele or Fayda ID and a land-holding certificate. The
documents are in **Amharic (Ge'ez script), Afaan Oromo or English**, often
bilingual, sometimes handwritten. Off-the-shelf OCR handles none of that well,
so the system lets each step be swapped and compared.

```mermaid
flowchart LR
    A[Photo] --> B[Crop<br/>auto · template · legacy]
    B --> C[OCR<br/>Surya · PaddleOCR · Tesseract<br/>MinerU · ensemble]
    C --> D[Field extraction<br/>labels · parsers · Ethiopian dates]
    D --> E[Verification<br/>per-document rules]
    E --> F[Cross-check<br/>ID name ↔ landholders]
    F --> G[pass · needs review · fail]
```

## The research behind the OCR choices

The engines on offer were chosen by benchmarking about 15 OCR and
vision-language models on cropped text lines from real documents (character
error rate, lower is better):

| Script | Best setup | CER | Runner-up |
|---|---|---|---|
| Printed Amharic | Surya Ethiopic + invented-text filter | **16.6%** (0.16 s/line) | Tesseract `amh`: 26.3% |
| Handwritten Afaan Oromo | PP-OCR | **13.6%** | MinerU2.5-Pro / dots.mocr: 27.1% |
| Handwritten Amharic | Surya Ethiopic + filter | 48.2% | — still an open problem |

The "invented-text filter" drops outputs longer than a crop could physically
hold. Without it, models trained on news text turn noise into whole sentences.

## Run it

```bash
uv sync
uv run uvicorn app.api.main:app --host 127.0.0.1 --port 8000 --reload   # API
uv run streamlit run app/ui/main.py --server.port 8501                  # UI
```

Open http://localhost:8501. API docs: http://127.0.0.1:8000/docs.
The desktop template maker (draw boxes with the mouse; needs
`sudo apt install python3-tk`):

```bash
uv run python -m src.tools.template_maker
```

Tests: `uv run pytest` (add `RUN_SLOW=1` to also run the real models on real images).

## What you can choose

For **each document** (ID card, land certificate):

| Step | Choices |
|---|---|
| Crop | **auto**: detect text lines and find fields by their printed labels · **template**: rectify the photo, then crop each field's box (choose a template, or create one in the UI) |
| Extraction | ID: name, ID number, date of birth, issue date, expiry date, sex · Land: landholder name(s), region, woreda, parcel ID, area, issue date |
| OCR | auto, Surya (Ge'ez), PaddleOCR (Latin), Tesseract, ensemble, MinerU2.5-Pro (Latin); plus the language: Amharic, Afaan Oromo, English |
| Verification | ID: name, ID number format, not expired, date of birth · Land: landholder name, known woreda, issue date |
| Output | any extracted field, red-line boxes, cropped lines / field crops, rectified image, raw OCR text |

Then **cross-verification**: does the ID name match a landholder.

**MinerU2.5-Pro** runs in its own worker process (`src/ocr/mineru_worker.py`,
started with `uv run --script`) because it needs a newer `transformers` than
Surya. The first time it is chosen, the worker installs its packages and
downloads the model (~2.5 GB); after that it loads in about 30 s and reads a
line in about 5 s on CPU. It reads Latin script only; on Ge'ez or empty crops
it writes nonsense with low confidence, which sends the field to review.

Fields a chosen verification, output or cross-check needs are extracted
automatically. An unreadable value always gives *needs review*, never *failed*.

## Layout

```
src/
  cv/            rectifier.py, line_detector.py (docTR), templates.py, drawing.py
                 templates/<document>/<name>.json   field boxes per layout
  ocr/           Surya, Paddle, Tesseract, MinerU backends, ensemble, engines.py (choice),
                 line_reader.py (reads detected lines, drops invented text)
  extraction/    labels.py (printed labels per language), field_finder.py,
                 parsers.py, names.py, dates.py (Ethiopian + English), extract.py
  verification/  rules.py (per document), cross.py, name_matcher.py, woredas.py
  pipeline/      options.py (every choice, validated), runner.py (runs them)
  cv/            legacy_cropper.py (the original OpenCV line cropper, a crop choice for ID cards)
  tools/         template_maker.py, crop_maker.py (draw boxes → labelled crop dataset)
app/
  api/           GET /options · GET/POST /templates · POST /templates/rectify · POST /run
  ui/            Streamlit app built from GET /options
```

The only document images in the repository are official specimens and mock-ups
(e.g. the Fayda "Test Test Test" card). No real person's document is kept.

## Notes

- Templates store the page size the photo is rectified to (ID card 856×540,
  A4 portrait or landscape) and each field's box as fractions of that page.
- Kebele IDs print only the issue date; the expiry is derived as issue date +
  1 year (as printed on the cards), configurable per run.
- The woreda check needs `src/verification/data/woredas.csv`
  (`woreda,zone,region[,woreda_am]`, e.g. from OCHA/HDX cod-ab-eth); without it
  any readable woreda passes.
- Handwritten values are the weak spot: the recognizers are trained on print.
