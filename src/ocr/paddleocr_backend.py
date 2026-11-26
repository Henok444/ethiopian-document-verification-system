from paddleocr import PaddleOCR

from src.ocr.base import BaseOCR, OCRResult, TextBlock


class PaddleOCR_Backend(BaseOCR):
    def __init__(self, lang: str = "en"):
        # Initialize PaddleOCR engine (show_log=False keeps console clean)
        self.ocr = PaddleOCR(use_angle_cls=False, lang=lang, show_log=False)

    def recognize(self, image, lang="en", psm=7):

        result = self.ocr.ocr(img=image, cls=False)

        if not result or result[0] is None:
            return OCRResult(text="", confidence=0.0, blocks=[], engine="paddleocr")

        block = []

        for item in result[0]:
            box = item[0]
            text, confidence = item[1]
            block.append(
                TextBlock(text=text.strip(), confidence=round(float(confidence), 3))
            )

        full_text = " ".join(b.text for b in block if block).strip()
        avg_confidence = sum(b.confidence for b in block) / len(block) if block else 0.0

        return OCRResult(
            text=full_text, confidence=avg_confidence, blocks=block, engine="paddleocr"
        )


if __name__ == "__main__":
    from pathlib import Path

    import cv2

    b = Path(__file__).resolve().parent

    path = b / "name.png"

    image = cv2.imread(path)

    p = PaddleOCR_Backend()
    result = p.recognize(image)
    print(result)
