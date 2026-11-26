import re

from src.extraction.schemas import NameField


def parse_name_from_national_id(
    raw_text: str,
    confidence: float = 1.0,
    lang: str = "eng"
) -> NameField:
    """
    Cleans OCR artifacts and splits a raw string into First, Father, and Grandfather names.
    Handles both Latin and Ge'ez (Amharic) scripts.
    """
    if not raw_text:
        raise ValueError("raw_text is empty")

  
    
    list_of_name  = [""]
    a = 0
    b = 2
    for i , char in enumerate(raw_text):
        if i < b:

            list_of_name[a] += char
        elif char != " ":
            list_of_name[a] += char 
        else:
            a += 1
            b = i +2
            list_of_name.append("")
    

    final_list_of_name = [name.strip() for name in list_of_name if len(name.strip())>2]
    if len(final_list_of_name) != 3:
        raise ValueError(f"expected 3 words separated by space but got {len(final_list_of_name)}")

    
    full_name = final_list_of_name[0] + " " + final_list_of_name[1] + " " + final_list_of_name[2]
    return NameField(first_name= final_list_of_name[0],
                     father_name= final_list_of_name[1],
                     grandfather_name= final_list_of_name[2] ,
                     full_name= full_name ,
                     confidence=confidence
                    )

def name_from_text(text: str, confidence: float = 1.0) -> NameField | None:
    """Up to 3 name parts from OCR text of a name crop; None if no name is left.

    Unlike parse_name_from_national_id this never raises: tokens with digits or
    without letters (OCR noise) are dropped and fewer than 3 parts are accepted.
    """
    words = [
        w
        for w in re.split(r"[\s፡]+", text)
        if any(c.isalpha() for c in w) and not any(c.isdigit() for c in w)
    ][:3]
    if not words:
        return None
    return NameField(
        first_name=words[0],
        father_name=words[1] if len(words) > 1 else "",
        grandfather_name=words[2] if len(words) > 2 else None,
        full_name=" ".join(words),
        confidence=confidence,
    )


if __name__ == "__main__":
    text = " ejig ayew damte"
    names = parse_name_from_national_id(text)

    print(names)