from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from app.api.schemas.pipeline import RunResponse
from app.api.services.pipeline_service import run_pipeline
from src.pipeline import catalog

router = APIRouter()


@router.get("/options", summary="Every choice the pipeline offers")
async def get_options() -> dict:
    return catalog()


@router.post(
    "/run",
    response_model=RunResponse,
    summary="Run the pipeline with the chosen options",
    description=(
        "`options` is a JSON string: {id_card: {...}, land_certificate: {...}, "
        "cross: [...]}. Each document takes language, crop (auto | template), "
        "template, fields, ocr_engine, verify, and outputs; see GET /options. "
        "Send the image for every document that has options."
    ),
)
async def run_endpoint(
    options: Annotated[str, Form(description="Run options as JSON")],
    id_image: Annotated[UploadFile | None, File(description="ID card image")] = None,
    land_image: Annotated[
        UploadFile | None, File(description="Land certificate image")
    ] = None,
) -> RunResponse:
    return await run_pipeline(options, id_image, land_image)
