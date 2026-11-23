from src.extraction.schemas import IDField
import re


def parse_national_id_number(
        raw_text: str, 
        confidence: float = 1.0
        ) -> IDField:

    text = raw_text.strip().replace(" " , "").replace("-", "")
    id_number = re.sub(r"^\D+|\D+$", "", text)

    if id_number.isdecimal() and len(id_number)==12:
        return IDField(
            id_number= id_number ,
            is_valid_format= True ,
            confidence= confidence
            )
        
    else:
        return IDField(
            id_number= None ,
            is_valid_format= False ,
            confidence= confidence
            )

if __name__ == "__main__":
    text = "df123456789-123 qw "
    print(parse_national_id_number(raw_text=text , confidence= 0.6))
