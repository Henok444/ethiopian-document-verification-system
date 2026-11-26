"""The configurable pipeline: choose crop, fields, OCR, verification, and outputs."""

from .options import CropMode, DocumentOptions, RunOptions, catalog, output_options
from .runner import DocumentResult, NoTemplateError, RunResult, process_document, run

__all__ = [
    "CropMode",
    "DocumentOptions",
    "DocumentResult",
    "NoTemplateError",
    "RunOptions",
    "RunResult",
    "catalog",
    "output_options",
    "process_document",
    "run",
]
