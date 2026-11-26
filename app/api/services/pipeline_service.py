import json

import cv2
import numpy as np
from fastapi import HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.api.schemas.pipeline import RunResponse
from app.core.config import settings
from src.pipeline import NoTemplateError, RunOptions, run


async def read_image(image_file: UploadFile) -> np.ndarray:
    """Check the type and size, read the upload once, and decode it in memory."""
    if image_file.content_type not in settings.ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid file type '{image_file.content_type}' for "
                f"'{image_file.filename}'. "
                f"Allowed types: {', '.join(sorted(settings.ALLOWED_IMAGE_TYPES))}"
            ),
        )
    data = await image_file.read()
    if len(data) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"'{image_file.filename}' is over {settings.MAX_FILE_SIZE_MB}MB",
        )
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"'{image_file.filename}' could not be decoded as an image",
        )
    return image


def parse_options(raw: str) -> RunOptions:
    try:
        options = RunOptions.from_dict(json.loads(raw))
        options.validate()
    except (json.JSONDecodeError, KeyError, ValueError, TypeError) as err:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid options: {err}",
        ) from err
    return options


async def run_pipeline(
    raw_options: str, id_image: UploadFile | None, land_image: UploadFile | None
) -> RunResponse:
    options = parse_options(raw_options)
    id_array = await read_image(id_image) if id_image else None
    land_array = await read_image(land_image) if land_image else None
    try:
        # OCR is CPU-heavy; run it off the event loop.
        result = await run_in_threadpool(
            run, options, id_image=id_array, land_image=land_array
        )
    except NoTemplateError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(err)
        ) from err
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(err)
        ) from err
    outputs = {
        "id_card": options.id_card.outputs if options.id_card else [],
        "land_certificate": (
            options.land_certificate.outputs if options.land_certificate else []
        ),
    }
    return RunResponse.from_result(result, outputs)
