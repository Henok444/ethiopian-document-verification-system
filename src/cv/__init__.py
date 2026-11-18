"""Computer Vision pipeline for Ethiopian Document Verification System."""
from .quality import QualityResult, assess_image_quality
from .rectifier import RectifyResult, rectify_document
from .segmenter import SegmentResult, segment
from .templates import DocumentTemplate, FieldDefinition, list_templates, load_template

__all__ = [
    "QualityResult",
    "assess_image_quality",
    "RectifyResult",
    "rectify_document",
    "SegmentResult",
    "segment",
    "DocumentTemplate",
    "FieldDefinition",
    "list_templates",
    "load_template",
]
