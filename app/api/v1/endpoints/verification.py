from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.api.schemas.verification import KebeleListResponse, NameCheckResponse
from app.api.services.verification_service import VerificationService
from src.cv_for_kebele_id import list_kebeles
from src.ocr_for_land_certificate_document import Language

router = APIRouter()


@router.get(
    "/kebeles",
    response_model=KebeleListResponse,
    summary="Kebeles that have an ID name template",
)
async def get_kebeles() -> KebeleListResponse:
    return KebeleListResponse(kebeles=list_kebeles())


@router.post(
    "/verify/loan",
    response_model=NameCheckResponse,
    summary="Check the borrower's ID name against the land certificate",
    description=(
        "Reads the name on the Kebele ID using the kebele's template and the "
        "landholder name(s) on the land certificate, and checks that they match. "
        "Returns 404 if the kebele has no template yet."
    ),
)
async def verify_loan(
    id_image: Annotated[
        UploadFile, File(description="Borrower's Kebele ID (PNG, JPEG)")
    ],
    land_image: Annotated[UploadFile, File(description="Land certificate (PNG, JPEG)")],
    land_language: Annotated[
        Language, Form(description="Language the land certificate is written in")
    ],
    kebele: Annotated[str, Form(description="Kebele that issued the ID card")],
    service: Annotated[VerificationService, Depends()],
) -> NameCheckResponse:
    return await service.verify_loan(id_image, land_image, land_language, kebele)
