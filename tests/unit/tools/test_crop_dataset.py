import zipfile

import cv2
import numpy as np
import pytest

from src.tools.crop_dataset import (
    crop_box,
    make_zip,
    next_name,
    read_labels,
    remove_crop,
    safe_name,
    save_crop,
)

IMAGE = np.arange(100 * 200 * 3, dtype=np.uint8).reshape(100, 200, 3)


def test_crop_box_pads_clips_and_accepts_any_drag_direction():
    assert crop_box(IMAGE, (50, 40, 10, 20)).shape == (20, 40, 3)
    assert crop_box(IMAGE, (0, 0, 10, 10), pad=5).shape == (15, 15, 3)
    with pytest.raises(ValueError, match="too small"):
        crop_box(IMAGE, (10, 10, 11, 11))


@pytest.mark.parametrize(
    ("name", "file"),
    [("crop_001", "crop_001.png"), ("ሙሉ ስም", "ሙሉ_ስም.png"), ("../a/b.PNG", "a_b.PNG")],
)
def test_safe_name(name, file):
    assert safe_name(name) == file


def test_safe_name_needs_a_name():
    with pytest.raises(ValueError):
        safe_name(" ../ ")


def test_save_crop_writes_the_image_and_its_label(tmp_path):
    path = save_crop(IMAGE, (10, 10, 60, 30), tmp_path, "name line", "ሙሉ ስም")
    assert path == tmp_path / "name_line.png"
    assert cv2.imread(str(path)).shape == (20, 50, 3)
    save_crop(IMAGE, (0, 0, 20, 20), tmp_path, "crop_002")
    assert read_labels(tmp_path) == {"name_line.png": "ሙሉ ስም", "crop_002.png": ""}
    assert (tmp_path / "labels.csv").read_bytes().startswith(b"\xef\xbb\xbf")  # Excel


def test_next_name_skips_used_names(tmp_path):
    assert next_name(tmp_path) == "crop_001"
    save_crop(IMAGE, (0, 0, 20, 20), tmp_path, "crop_001")
    assert next_name(tmp_path) == "crop_002"


def test_remove_crop_and_zip(tmp_path):
    out = tmp_path / "set"
    save_crop(IMAGE, (0, 0, 20, 20), out, "a", "Caalaa")
    save_crop(IMAGE, (0, 0, 20, 20), out, "b", "Fayyisaa")
    remove_crop(out, "a.png")
    assert not (out / "a.png").exists()
    assert read_labels(out) == {"b.png": "Fayyisaa"}
    with zipfile.ZipFile(make_zip(out)) as z:
        assert sorted(z.namelist()) == ["b.png", "labels.csv"]
