"""
Surya Ethiopic OCR adapter for Amharic / Ge'ez line-level recognition.
Uses fine-tuned checkpoints from kiyam/surya-fidel-hhd-ethiopic.
"""

from pathlib import Path

import numpy as np
from PIL import Image

from src.ocr.base import BaseOCR, OCRResult, TextBlock


class SuryaEthiopicOCR(BaseOCR):
    def __init__(
        self,
        checkpoint: str = "kiyam/surya-fidel-hhd-ethiopic",
        device: str = "cpu",
    ):
        self.checkpoint = checkpoint
        self.device = device
        self._predictor = None

    def _get_predictor(self):
        if self._predictor is None:
            from surya.recognition import RecognitionPredictor

            self._predictor = RecognitionPredictor(
                checkpoint=self.checkpoint, device=self.device
            )
            # Optimize image processor for horizontal line crops
            self._predictor.processor.image_processor.max_size = {
                "height": 256,
                "width": 1024,
            }
        return self._predictor

    def recognize(
        self,
        image: np.ndarray | Path | str,
        lang: str = "amh",
        psm: int = 7,
    ) -> OCRResult:
        if isinstance(image, (str, Path)):
            pil_img = Image.open(image).convert("RGB")
            np_img = np.array(pil_img)
        elif isinstance(image, np.ndarray):
            np_img = image
            if len(image.shape) == 3 and image.shape[2] == 3:
                import cv2

                pil_img = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
            else:
                pil_img = Image.fromarray(image).convert("RGB")
        else:
            pil_img = image.convert("RGB")
            np_img = np.array(pil_img)

        # Pre-flight blank / solid-color image guard to prevent model hallucination
        gray = np_img if len(np_img.shape) == 2 else np.mean(np_img, axis=2)
        if np.std(gray) < 5.0:
            return OCRResult(
                text="", confidence=0.0, blocks=[], engine="surya_ethiopic"
            )

        predictor = self._get_predictor()

        images = [pil_img]
        langs = [["am"]]

        # Direct batch_recognition for line crops (bypasses full-page layout slicing)
        texts, confidences = predictor.batch_recognition(images, langs)

        if not texts or not texts[0]:
            return OCRResult(
                text="", confidence=0.0, blocks=[], engine="surya_ethiopic"
            )

        extracted_text = str(texts[0]).strip()
        confidence = (
            float(confidences[0])
            if confidences and confidences[0] is not None
            else 0.90
        )

        return OCRResult(
            text=extracted_text,
            confidence=confidence,
            blocks=[TextBlock(text=extracted_text, confidence=confidence)],
            engine="surya_ethiopic",
        )


if __name__ == "__main__":
    import cv2

    b = Path(__file__).resolve().parent
    img_path = b / "line_001.png"
    if img_path.exists():
        ocr = SuryaEthiopicOCR()
        res = ocr.recognize(cv2.imread(str(img_path)), lang="amh")
        print("Recognized Amharic Text:", res.text)
        print("Confidence:", res.confidence)
