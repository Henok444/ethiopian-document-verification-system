import numpy as np
import pytest

from src.cv_for_kebele_id import (
    KebeleTemplate,
    Script,
    crop_name,
    list_kebeles,
    load_template,
    normalize_box,
    save_template,
    template_path,
)


def test_normalize_box_orders_corners_and_clamps_to_the_image():
    assert normalize_box(300, 80, 100, 20, width=400, height=200) == (
        0.25,
        0.1,
        0.75,
        0.4,
    )
    assert normalize_box(-10, 0, 500, 100, width=400, height=200) == (
        0.0,
        0.0,
        1.0,
        0.5,
    )


def test_normalize_box_rejects_a_box_without_area():
    with pytest.raises(ValueError):
        normalize_box(50, 50, 50, 90, width=400, height=200)


def test_save_load_and_list_templates(tmp_path):
    save_template(
        KebeleTemplate("Ganda 01", Script.LATIN, (0.2, 0.1, 0.9, 0.2)), tmp_path
    )
    save_template(
        KebeleTemplate("ነዋሪ ቀበሌ", Script.GEEZ, (0.1, 0.4, 0.6, 0.5)), tmp_path
    )

    loaded = load_template("ganda  01", tmp_path)  # case and spacing insensitive
    assert loaded.kebele == "Ganda 01"
    assert loaded.script == Script.LATIN
    assert loaded.name_box == (0.2, 0.1, 0.9, 0.2)
    assert loaded.created
    assert list_kebeles(tmp_path) == ["Ganda 01", "ነዋሪ ቀበሌ"]
    assert load_template("Unknown", tmp_path) is None


def test_saving_again_replaces_the_template(tmp_path):
    save_template(KebeleTemplate("Ganda 01", Script.LATIN, (0, 0, 0.5, 0.5)), tmp_path)
    save_template(KebeleTemplate("Ganda 01", Script.GEEZ, (0, 0, 1, 1)), tmp_path)
    assert load_template("Ganda 01", tmp_path).script == Script.GEEZ
    assert list_kebeles(tmp_path) == ["Ganda 01"]


def test_empty_kebele_name_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        template_path("  ", tmp_path)


def test_list_kebeles_without_folder(tmp_path):
    assert list_kebeles(tmp_path / "missing") == []


def test_crop_name_scales_the_box_to_the_image():
    image = np.zeros((200, 400, 3), np.uint8)
    template = KebeleTemplate("k", Script.LATIN, (0.25, 0.1, 0.75, 0.4))
    assert crop_name(image, template).shape == (60, 200, 3)
