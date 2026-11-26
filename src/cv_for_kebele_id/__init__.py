"""Kebele ID name reading from per-kebele templates (one drawn name box each)."""

from .templates import (
    KebeleTemplate,
    Script,
    crop_name,
    list_kebeles,
    load_template,
    normalize_box,
    save_template,
    template_path,
)

__all__ = [
    "KebeleTemplate",
    "Script",
    "crop_name",
    "list_kebeles",
    "load_template",
    "normalize_box",
    "save_template",
    "template_path",
]
