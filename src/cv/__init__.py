"""Computer vision: rectification, text-line detection, templates, drawing."""

from .drawing import draw_boxes, to_pixels
from .line_detector import TextLine, detect_lines
from .rectifier import RectifyResult, rectify_document
from .templates import (
    PAGE_SIZES,
    Document,
    Template,
    crop_box,
    list_templates,
    load_template,
    normalize_box,
    save_template,
    template_path,
)

__all__ = [
    "PAGE_SIZES",
    "Document",
    "RectifyResult",
    "Template",
    "TextLine",
    "crop_box",
    "detect_lines",
    "draw_boxes",
    "list_templates",
    "load_template",
    "normalize_box",
    "rectify_document",
    "save_template",
    "template_path",
    "to_pixels",
]
