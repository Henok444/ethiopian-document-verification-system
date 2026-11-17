"""Computer Vision pipeline for Ethiopian Document Verification System."""
from .quality import QualityResult, assess_image_quality

__all__ = ["QualityResult", "assess_image_quality"]
