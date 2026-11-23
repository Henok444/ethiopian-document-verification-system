from typing import Optional
import numpy as np

from src.ocr.base import BaseOCR, OCRResult
from src.ocr.tesseract_backend import TesseractOCR
from src.ocr.paddleocr_backend import PaddleOCR_Backend
from src.ocr.surya_backend import SuryaEthiopicOCR


class EnsembleOCR(BaseOCR):
    def __init__(
        self,
        tesseract_engine: Optional[TesseractOCR] = None,
        paddle_engine: Optional[PaddleOCR_Backend] = None,
        surya_engine: Optional[SuryaEthiopicOCR] = None
    ):
        self.tesseract = tesseract_engine or TesseractOCR()
        self.paddle = paddle_engine or PaddleOCR_Backend()
        self.surya = surya_engine or SuryaEthiopicOCR()

    def recognize(self, image: np.ndarray, lang: str = "eng", psm: int = 7) -> OCRResult:
        """
        Runs ensemble strategy between Tesseract and PaddleOCR.
        """
        if lang == "amh":
            try:
                return self.surya.recognize(image, lang="amh")
            except Exception:
                # Graceful fallback to Tesseract if Surya model is unavailable
                return self.tesseract.recognize(image=image, lang="amh", psm=psm)

        paddle_ocr = self.paddle

        paddle_result = paddle_ocr.recognize(image=image , lang=lang , psm=psm)

        tesseract_ocr = self.tesseract

        tesseract_result = tesseract_ocr.recognize(image=image , lang=lang , psm=psm)

        pad_conf = paddle_result.confidence
        tes_conf = tesseract_result.confidence

        if pad_conf == tes_conf:
            result = OCRResult(text= paddle_result.text , 
                               confidence= tes_conf+ ((1-tes_conf)/2) if tes_conf != 0.0 else 0.0 , 
                               blocks= tesseract_result.blocks ,
                               engine= "paddle + tesseract"
                               ) 
        elif pad_conf > tes_conf:
            result = paddle_result
        else:
            result = tesseract_result
        
        return result
if __name__ == "__main__":
    from pathlib import Path
    import cv2

    b = Path(__file__).resolve().parent
    path = b / "name.png" 
    image = cv2.imread(path)
    engine = EnsembleOCR()


    print(engine.recognize(image , lang= "amh"))

