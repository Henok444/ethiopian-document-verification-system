"""MinerU backend tests with a stand-in worker that speaks the same protocol."""

import sys
import textwrap

import numpy as np
import pytest

from src.ocr import engines
from src.ocr.engines import ENGINE_LABELS, Language, OcrEngine, recognizer
from src.ocr.mineru_backend import MinerUError, MinerUOCR

FAKE_WORKER = textwrap.dedent(
    """
    import base64, io, json, sys
    from PIL import Image

    print(json.dumps({"ready": True}), flush=True)
    for line in sys.stdin:
        image = Image.open(io.BytesIO(base64.b64decode(json.loads(line)["image"])))
        w, h = image.size
        if w == 13:
            print(json.dumps({"error": "ValueError: bad crop"}), flush=True)
        elif w == 14:
            sys.exit(3)
        else:
            reply = {"text": f" read {w}x{h} ", "confidence": 0.95}
            print(json.dumps(reply), flush=True)
    """
)


@pytest.fixture
def worker(tmp_path):
    script = tmp_path / "fake_worker.py"
    script.write_text(FAKE_WORKER)
    ocr = MinerUOCR(command=[sys.executable, str(script)])
    yield ocr
    ocr.close()


def crop(width, height=10):
    return np.full((height, width, 3), 255, np.uint8)


def test_reads_crops_with_one_worker(worker):
    first = worker.recognize(crop(40))
    pid = worker._process.pid
    second = worker.recognize(crop(50, 20))
    assert (first.text, first.confidence) == ("read 40x10", 0.95)
    assert first.engine == "mineru"
    assert second.text == "read 50x20"
    assert worker._process.pid == pid  # the model is loaded once


def test_worker_errors_are_reported_and_it_keeps_serving(worker):
    with pytest.raises(MinerUError, match="bad crop"):
        worker.recognize(crop(13))
    assert worker.recognize(crop(30)).text == "read 30x10"


def test_a_crashed_worker_is_restarted_on_the_next_crop(worker):
    with pytest.raises(MinerUError, match="stopped"):
        worker.recognize(crop(14))
    assert worker.recognize(crop(30)).text == "read 30x10"


def test_empty_crop_is_not_sent():
    ocr = MinerUOCR(command=["false"])  # would fail if started
    result = ocr.recognize(np.zeros((0, 0, 3), np.uint8))
    assert (result.text, result.confidence) == ("", 0.0)


def test_mineru_is_an_engine_choice(monkeypatch, worker):
    assert OcrEngine.MINERU in ENGINE_LABELS
    monkeypatch.setattr(engines, "_mineru", lambda: worker)
    read = recognizer(OcrEngine.MINERU, Language.AFAAN_OROMO)
    assert read(crop(60)).text == "read 60x10"
