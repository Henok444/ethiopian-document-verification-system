from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.api.schemas.verification import LoanVerificationResponse
from app.api.services.verification_service import VerificationService
from src.ocr_for_land_certificate_document import Language

router = APIRouter()


@router.post(
    "/verify/loan",
    response_model=LoanVerificationResponse,
    summary="Verify a loan collateral application",
    description=(
        "Reads the borrower's ID card and land certificate, verifies each, and "
        "checks that the borrower is a registered landholder."
    ),
)
async def verify_loan(
    id_image: Annotated[UploadFile, File(description="Borrower's ID card (PNG, JPEG)")],
    land_image: Annotated[UploadFile, File(description="Land certificate (PNG, JPEG)")],
    land_language: Annotated[
        Language, Form(description="Language the land certificate is written in")
    ],
    service: Annotated[VerificationService, Depends()],
    woreda: Annotated[
        str | None, Form(description="Woreda stated on the application")
    ] = None,
    id_language: Annotated[
        Language | None,
        Form(description="Language of the ID card (default: land_language)"),
    ] = None,
    use_id_template: Annotated[
        bool,
        Form(description="Read the ID with the Fayda template instead of lines"),
    ] = False,
) -> LoanVerificationResponse:
    return await service.verify_loan(
        id_image, land_image, land_language, woreda, id_language, use_id_template
    )
