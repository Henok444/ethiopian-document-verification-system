from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.api.schemas.pipeline import RectifiedImage, TemplateIn, TemplateOut, encode_png
from app.api.services.pipeline_service import read_image
from src.cv.rectifier import rectify_document
from src.cv.templates import (
    PAGE_SIZES,
    Document,
    Template,
    list_templates,
    load_template,
    save_template,
    template_path,
)
from src.extraction.extract import FIELDS

router = APIRouter(prefix="/templates", tags=["Templates"])


@router.get("/{document}", summary="Names of a document's templates")
async def get_templates(document: Document) -> dict[str, list[str]]:
    return {"templates": list_templates(document)}


@router.get("/{document}/{name}", response_model=TemplateOut, summary="One template")
async def get_template(document: Document, name: str) -> TemplateOut:
    template = load_template(document, name)
    if template is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"There is no {document.value} template named '{name}' yet",
        )
    return TemplateOut(
        name=template.name,
        document=template.document,
        page_size=template.page_size,
        fields=template.fields,
    )


@router.post(
    "/rectify",
    response_model=RectifiedImage,
    summary="Rectify an image to draw a template on",
)
async def rectify(
    image: Annotated[UploadFile, File(description="A photo of the document")],
    page_shape: Annotated[
        str, Form(description=f"One of: {', '.join(PAGE_SIZES)}")
    ] = "id_card",
) -> RectifiedImage:
    if page_shape not in PAGE_SIZES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"page_shape must be one of {', '.join(PAGE_SIZES)}",
        )
    array = await read_image(image)
    result = await run_in_threadpool(rectify_document, array, *PAGE_SIZES[page_shape])
    return RectifiedImage(
        image=encode_png(result.warped, max_width=10_000),
        page_size=PAGE_SIZES[page_shape],
        corners_found=result.corners_found,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Save a template",
    description="Returns 409 if the name exists, unless overwrite is true.",
)
async def create_template(body: TemplateIn) -> dict[str, str]:
    unknown = [f for f in body.fields if f not in FIELDS[body.document]]
    if unknown or not body.fields:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Fields must be among {', '.join(FIELDS[body.document])}"
            + (f"; unknown: {', '.join(unknown)}" if unknown else ""),
        )
    if any(
        not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1)
        for x1, y1, x2, y2 in body.fields.values()
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Boxes must be fractions 0-1 with x1 < x2 and y1 < y2",
        )
    try:
        path = template_path(body.document, body.name)
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(err)
        ) from err
    if path.exists() and not body.overwrite:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A {body.document.value} template named '{body.name}' exists",
        )
    save_template(Template(body.name, body.document, body.page_size, dict(body.fields)))
    return {"name": body.name, "document": body.document.value}
