"""MinerU2.5-Pro as an OCR engine, through a separate worker process.

The worker (src/ocr/mineru_worker.py) has its own dependencies, so it runs with
`uv run --script`. It is started on first use and kept running, so the model is
loaded once; each crop is sent to it and its reading comes back.
"""

import atexit
import base64
import json
import shutil
import subprocess
import threading
from pathlib import Path

import cv2
import numpy as np

from src.ocr.base import BaseOCR, OCRResult, TextBlock

WORKER = Path(__file__).with_name("mineru_worker.py")
ENGINE = "mineru"


class MinerUError(RuntimeError):
    pass


def default_command() -> list[str]:
    uv = shutil.which("uv")
    if uv is None:
        raise MinerUError("The MinerU engine needs `uv` on the PATH for its worker")
    return [uv, "run", "--quiet", "--script", str(WORKER)]


class MinerUOCR(BaseOCR):
    def __init__(self, command: list[str] | None = None):
        self._command = command
        self._process: subprocess.Popen | None = None
        self._lock = threading.Lock()  # one request at a time per worker
        atexit.register(self.close)

    def _start(self) -> subprocess.Popen:
        process = subprocess.Popen(
            self._command or default_command(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=None,  # worker logs go to the server's console
            text=True,
            encoding="utf-8",
        )
        # Wait for the model to load; the first start also downloads it.
        if self._read(process).get("ready") is not True:
            process.kill()
            raise MinerUError("The MinerU worker did not start properly")
        return process

    @staticmethod
    def _read(process: subprocess.Popen) -> dict:
        line = process.stdout.readline()
        if not line:
            code = process.poll()
            raise MinerUError(
                f"The MinerU worker stopped (exit code {code}); see the server log"
            )
        return json.loads(line)

    def _ask(self, image_png: bytes) -> dict:
        with self._lock:
            if self._process is None or self._process.poll() is not None:
                self._process = self._start()
            request = {"image": base64.b64encode(image_png).decode("ascii")}
            try:
                self._process.stdin.write(json.dumps(request) + "\n")
                self._process.stdin.flush()
                return self._read(self._process)
            except (BrokenPipeError, MinerUError):
                self._process = None  # restarted on the next request
                raise

    def recognize(
        self, image: np.ndarray, lang: str = "eng", psm: int = 7
    ) -> OCRResult:
        """Read one crop (BGR or grayscale). lang/psm are ignored."""
        if image is None or image.size == 0:
            return OCRResult(text="", confidence=0.0, engine=ENGINE)
        ok, png = cv2.imencode(".png", image)
        if not ok:
            raise MinerUError("Could not encode the crop as PNG")
        reply = self._ask(png.tobytes())
        if "error" in reply:
            raise MinerUError(f"MinerU could not read the crop: {reply['error']}")
        text = reply.get("text", "").strip()
        confidence = float(reply.get("confidence", 0.0)) if text else 0.0
        blocks = [TextBlock(text=text, confidence=confidence)] if text else []
        return OCRResult(text=text, confidence=confidence, blocks=blocks, engine=ENGINE)

    def close(self) -> None:
        process, self._process = self._process, None
        if process is not None and process.poll() is None:
            process.stdin.close()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
