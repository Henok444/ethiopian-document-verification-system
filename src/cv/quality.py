from dataclasses import dataclass
from typing import Dict, Any, Tuple
import numpy as np
import cv2


@dataclass
class QualityResult:
    is_valid: bool
    blur_score: float
    brightness_score: float
    resolution: Tuple[int, int]   # (height, width)
    rejection_reasons: list[str]  # e.g., ["Image is too blurry", "Image is too dark"]

def assess_image_quality(
    image: np.ndarray,
    min_resolution: Tuple[int, int] = (300, 300),
    blur_threshold: float = 80.0,
    brightness_range: Tuple[float, float] = (50.0, 220.0),
) -> QualityResult:
    """
    Evaluates raw image quality before feeding it into downstream OCR models.
    """

    reason_list = []
    # resolution test
    min_h = min_resolution[0]
    min_w = min_resolution[1]

    if len(image.shape) == 3:
        height , width , channels = image.shape 
    else:
        height , width = image.shape # if the image is grayscale 

    resolution = (height, width)


    pass_resolution_test = bool(height > min_h and width >min_w)
    if not pass_resolution_test:
        reason_list.append(f"Resolution too low: {height}x{width} (minimum required is {min_h}x{min_w})")


    # blur detection test
    if len(image.shape) == 3:
        gray_img = cv2.cvtColor(image , cv2.COLOR_BGR2GRAY)
        # 1. Apply the Laplacian (calculates the 2nd spatial derivative / edge sharpness)
        laplacian = cv2.Laplacian(gray_img, cv2.CV_64F)

        # 2. THEN take the variance of that Laplacian response
        blur_score = float(laplacian.var())
    else:
        # 1. Apply the Laplacian (calculates the 2nd spatial derivative / edge sharpness)
        laplacian = cv2.Laplacian(image, cv2.CV_64F)

        # 2. THEN take the variance of that Laplacian response
        blur_score = float(laplacian.var())
            


    pass_variance_test = bool(blur_score>= blur_threshold)

    if not pass_variance_test:
        reason_list.append(f"Image is too blurry: score {blur_score:.1f} (minimum threshold is {blur_threshold})")

    # brightness or exposser detection
    max_brightness = brightness_range[1]
    min_brightness = brightness_range[0]

    if len(image.shape) == 3:

        brightness = float(np.mean(gray_img))
    else:
        brightness = float(np.mean(image))

    pass_max_brightness_test = bool( brightness < max_brightness)
    if not pass_max_brightness_test:
        reason_list.append(f"Image is overexposed/glary: brightness {brightness:.1f} (maximum is {max_brightness})")
    
    
    pass_min_brightness_test = bool(brightness > min_brightness)
    if not pass_min_brightness_test:
        reason_list.append(f"Image is too dark: brightness {brightness:.1f} (minimum is {min_brightness})")



    # check if it pass all tests 

    final_result = bool(pass_min_brightness_test and pass_max_brightness_test and pass_resolution_test and pass_variance_test)
    return QualityResult(
        is_valid= final_result , 
        blur_score= blur_score , 
        brightness_score= brightness , 
        resolution= resolution , 
        rejection_reasons= reason_list

    )



