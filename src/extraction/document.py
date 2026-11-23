from src.extraction.schemas import ExtractedDocument 
from src.ocr.base import OCRResult


from src.extraction.name import parse_name_from_national_id
from src.extraction.date import parse_national_id_date_en
from src.extraction.id_number import parse_national_id_number
from src.extraction.gender import parse_gender_from_national_id



def extract_national_id(
        ocr_fields: dict[str, OCRResult] ,
        ) -> ExtractedDocument:


        name_field = ocr_fields["full_name_en"]
        try:
            name = parse_name_from_national_id(
                    raw_text= name_field.text, 
                    confidence= name_field.confidence , 

            )
        except ValueError:
              name = None

        date_of_expiry_field = ocr_fields["date_of_expiry_en"]

        date_of_expiry =  parse_national_id_date_en(
                raw_text= date_of_expiry_field.text ,
                confidence= date_of_expiry_field.confidence ,
                check_expiry= True
                )

        date_of_birth_field = ocr_fields["date_of_birth_en"]

        date_of_birth = parse_national_id_date_en(
                raw_text= date_of_birth_field.text ,
                confidence= date_of_birth_field.confidence 
        )


        id_number_field = ocr_fields["id"]

        id_number = parse_national_id_number(
                raw_text= id_number_field.text ,
                confidence= id_number_field.confidence
        )

        gender_field = ocr_fields["sex_en"]

        gender = parse_gender_from_national_id(
                raw_text= gender_field.text , 
                confidence= gender_field.confidence 
        )




        return ExtractedDocument(
            document_type= "national_id", 
            name= name , 
            date_of_birth= date_of_birth , 
            date_of_expiry= date_of_expiry, 
            id_number= id_number, 
            sex= gender,
            raw_fields= ocr_fields
        )

