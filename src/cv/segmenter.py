from dataclasses import dataclass
from pathlib import Path
import numpy as np 
from typing import Union
import cv2

from src.cv.rectifier import rectify_document
from src.cv.quality import assess_image_quality 
from src.cv.templates import load_template , DocumentTemplate



@dataclass
class SegmentResult:
    passed_quality_test: bool 
    rejection_reason:list[list]
    cropped_images: dict[str,  np.ndarray]
    


BASE = Path(__file__).resolve().parent

def segment(
    img: Union[np.ndarray, Path, str],
    template_name: str = "national_id_v1"
) -> SegmentResult:
    # If the caller passed a file path, read it from disk
    if isinstance(img, (str, Path)):
        image = cv2.imread(str(img))
        if image is None:
            raise FileNotFoundError(f"Could not load image from {img}")
    # If the caller passed an already-loaded image array (e.g. from FastAPI / Streamlit)
    elif isinstance(img, np.ndarray):
        image = img
    else:
        raise TypeError(f"Expected np.ndarray, Path, or str, got {type(img)}")

    
    quality_result = assess_image_quality(image)

    if quality_result.is_valid == False:
        return  SegmentResult(
            passed_quality_test=False, 
            rejection_reason=quality_result.rejection_reasons,
            cropped_images= None           
            )
    rectify_result = rectify_document(image)
    template = load_template(template_name)


    return SegmentResult(
        passed_quality_test=True , 
        rejection_reason=None, 
        cropped_images= template.crop_all(rectify_result.warped)
                         )

if __name__ == "__main__":
    import cv2
    image_path = Path(__file__).resolve().parent / "final.jpeg"
    

    print(segment(image_path , "national_id_v1"))