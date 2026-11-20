from typing import Optional
from src.extraction.schemas import DateField
from datetime import date
from difflib import get_close_matches


  # Output: YYYY-MM-DD (e.g., 2026-11-20)
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def parse_national_id_date_en(
    raw_text: str,
    confidence: float = 1.0,
    check_expiry: bool = False
) -> DateField:
    """
    Parses both Gregorian (e.g. '11/Sep/1991' or '2030-11-17') and
    Ethiopian Ge'ez dates (e.g. '01/06/1984' or '12/ጥር/2016').
    If check_expiry=True, computes whether the date is before today.
    """

    if not raw_text:
        raise ValueError(f"raw_text is empty")

  
    
    date_list  = [""]
    a = 0
    for i , char in enumerate(raw_text):

        if char != "/":
            date_list[a] += char 
        else:
            a += 1

            date_list.append("")

    
       
    final_list = [d.strip() for d in date_list if d.strip()]
    if len(final_list) != 3:
        raise ValueError(f"expected 3 words separated by space but got {len(final_list)}")


    matches = get_close_matches(final_list[1].strip().lower() , 
                                MONTHS, 
                                n=1, 
                                cutoff=0.6)

    if matches:
            final_list[1] = str(MONTHS.index(matches[0]) +1) 

    else:
        raise ValueError(f"extracted month '{final_list[1]}' is not correct")

    final_list = [final_list[2] , final_list[1] , final_list [0]]

    if check_expiry:
        today = date.today()
        expiry_date = date(int(final_list[0]), int(final_list[1]), int(final_list[2]))

        if today > expiry_date:
            expirey_check_value = True
        else:
            expirey_check_value = False
    else:
        expirey_check_value = None
    parsed_date = date(int(final_list[0]), int(final_list[1]), int(final_list[2]))
    iso_date = parsed_date.isoformat()  # Produces 'YYYY-MM-DD' automatically!
    return DateField(raw_text=raw_text , 
                     gregorian_date=iso_date , 
                     confidence= confidence , 
                     is_expired= expirey_check_value ,
                    )
if __name__ == "__main__":
    text = "23/sepd  /  2003"
    dates = parse_national_id_date_en(text , check_expiry=True , confidence= 0.5)

    print(dates)