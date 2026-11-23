from src.extraction.schemas import GenderField


def parse_gender_from_national_id(
        raw_text: str , 
        confidence: float = 1.0 
    )->GenderField:


    gender = raw_text.strip().replace(" " , "").lower()

    if gender == "male" or gender == "female":

        return GenderField(
            gender=  gender,
            confidence= confidence ,

        )
    else:
        return GenderField(
            gender=  None,
            confidence= confidence ,

        )

