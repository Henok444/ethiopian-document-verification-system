import numpy as np
import pytest

from src.cv.templates import (
    DocumentTemplate,
    FieldDefinition,
    list_templates,
    load_template,
)


def test_list_templates_finds_national_id():
    available = list_templates()
    assert "national_id_v1" in available


def test_load_template_valid():
    template: DocumentTemplate = load_template("national_id_v1")
    assert template.name == "national_id_v1"
    assert template.size == (856, 540)
    assert len(template.fields) >= 5

    name_field = template.get_field("full_name_en")
    assert name_field is not None
    assert name_field.lang == "eng"
    assert name_field.kind == "text"


def test_field_crop_execution():
    template: DocumentTemplate = load_template("national_id_v1")
    dummy_img = np.zeros((540, 856, 3), dtype=np.uint8)

    crops = template.crop_all(dummy_img)
    assert "full_name_en" in crops
    assert "id" in crops
    assert "sex_en" in crops

    for name, crop in crops.items():
        assert isinstance(crop, np.ndarray)
        assert crop.shape[0] > 0
        assert crop.shape[1] > 0


def test_load_missing_template_raises():
    with pytest.raises(FileNotFoundError):
        load_template("non_existent_document_template")
