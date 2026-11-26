import json
from pathlib import Path

import cv2

IMAGE = "/home/vini/06-work/ethiopian-document-verification-system/data/kebele_id/kebele_id_2.png"       # the rectified reference image
NAME = "kebele_amhara_id_v1"

# name, x1, y1, x2, y2 (pixels, read off grid.png), lang, kind
BOXES = [
    ("full_name_en", 20, 20, 360 , 90, "amh", "text")
    
    ]
"""
national id 
BOXES = [
    ("full_name_en", 320, 170, 600, 210, "eng", "text"),
    ("date_of_birth_en",     320, 250, 600, 280, "eng", "date"),
    ("date_of_expiry_en" , 320, 325 , 600 , 360 , "eng" , "date") , 
    ("sex_en" , 620 , 320 , 720 , 360 , "eng" , "txt") ,
    ("id"  , 420 , 460 , 660 ,510 , "eng" , "number")
    
    ]
    """

img = cv2.imread(IMAGE)
H, W = img.shape[:2]

fields = []
for name, x1, y1, x2, y2, lang, kind in BOXES:
    if not (0 <= x1 < x2 <= W and 0 <= y1 < y2 <= H):
        raise SystemExit(f"box {name!r} is outside the {W}x{H} image or has x1>=x2 / y1>=y2")
    fields.append(dict(name=name,
                       box=[round(x1 / W, 4), round(y1 / H, 4), round(x2 / W, 4), round(y2 / H, 4)],
                       lang=lang, kind=kind, psm=7))

out = Path("templates")
out.mkdir(exist_ok=True)
(out / f"{NAME}.json").write_text(
    json.dumps(dict(name=NAME, size=[W, H], fields=fields), ensure_ascii=False, indent=2),
    encoding="utf-8")

vis = img.copy()
for name, x1, y1, x2, y2, *_ in BOXES:
    cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 0, 255), 2)
    cv2.putText(vis, name, (x1, max(y1 - 4, 12)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
cv2.imwrite(str(out / f"{NAME}_check.png"), vis)
print(f"saved templates/{NAME}.json ({len(fields)} fields) and templates/{NAME}_check.png")