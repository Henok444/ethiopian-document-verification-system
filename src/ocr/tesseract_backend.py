from src.ocr.base import BaseOCR
from src.ocr.base import OCRResult , TextBlock
from pytesseract import Output 
import pytesseract




class TesseractOCR(BaseOCR):

    def recognize(self, image, lang = "eng", psm = 7):

        data = pytesseract.image_to_data(image=image , 
                                         lang= lang , 
                                         config= f"--psm {psm}" , 
                                         output_type=Output.DICT)
        blocks = []
        for tex, conf in zip(data["text"], data["conf"]):
            clean_word = tex.strip()
            if clean_word and conf > 0:
                blocks.append(TextBlock(text=clean_word, confidence=conf / 100.0))

        text = " ".join(b.text for b in blocks).strip()
        av_conf = sum(b.confidence for b in blocks) / len(blocks) if blocks else 0.0

        return OCRResult(text=text, confidence=av_conf, blocks=blocks, engine="tesseract")

if __name__ == "__main__":

    from pathlib import Path
    import cv2

    b = Path(__file__).resolve().parent 

    path = b / "full_name_en.png"
    image = cv2.imread(path)
    g = TesseractOCR()
    r = g.recognize(image= image)
    print(r)



    