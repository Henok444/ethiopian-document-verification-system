import numpy as np
import pytest

from src.cv.templates import (
    Document,
    Template,
    crop_box,
    list_templates,
    load_template,
    normalize_box,
    save_template,
    template_path,
)

ID, LAND = Document.ID_CARD, Document.LAND_CERTIFICATE


def test_normalize_box_orders_corners_and_clamps():
    assert normalize_box(300, 80, 100, 20, 400, 200) == (0.25, 0.1, 0.75, 0.4)
    assert normalize_box(-10, 0, 500, 100, 400, 200) == (0.0, 0.0, 1.0, 0.5)
    with pytest.raises(ValueError):
        normalize_box(50, 50, 50, 90, 400, 200)


def test_save_load_and_list_per_document(tmp_path):
    save_template(
        Template("Ganda 01", ID, (856, 540), {"name": (0.2, 0.1, 0.9, 0.2)}), tmp_path
    )
    save_template(
        Template("Map card", LAND, (1414, 1000), {"woreda": (0.5, 0.4, 0.7, 0.5)}),
        tmp_path,
    )

    loaded = load_template(ID, "ganda  01", tmp_path)  # case and spacing insensitive
    assert loaded.document == ID
    assert loaded.page_size == (856, 540)
    assert loaded.fields == {"name": (0.2, 0.1, 0.9, 0.2)}
    assert loaded.created
    assert list_templates(ID, tmp_path) == ["Ganda 01"]
    assert list_templates(LAND, tmp_path) == ["Map card"]
    assert load_template(LAND, "Ganda 01", tmp_path) is None


def test_template_needs_a_name_and_a_box(tmp_path):
    with pytest.raises(ValueError):
        template_path(ID, "  ", tmp_path)
    with pytest.raises(ValueError):
        save_template(Template("empty", ID, (856, 540), {}), tmp_path)


def test_crop_box_scales_to_the_image():
    image = np.zeros((200, 400, 3), np.uint8)
    assert crop_box(image, (0.25, 0.1, 0.75, 0.4)).shape == (60, 200, 3)


def test_shipped_templates_load():
    assert {"national_id_v1", "tekeze"} <= set(list_templates(ID))
    fayda = load_template(ID, "national_id_v1")
    assert set(fayda.fields) == {
        "name",
        "date_of_birth",
        "expiry_date",
        "sex",
        "id_number",
    }
