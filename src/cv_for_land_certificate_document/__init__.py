"""Layout-agnostic text-line segmentation for land certificate documents."""
from .line_detector import TextLine, detect_lines
from .segmenter import segment

__all__ = [
    "TextLine",
    "detect_lines",
    "segment",
]
