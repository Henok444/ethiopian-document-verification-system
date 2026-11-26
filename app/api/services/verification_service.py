import cv2
import numpy as np
from fastapi import HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.api.schemas.verification import NameCheckResponse
from app.core.config import settings
from src.cv_for_kebele_id import load_template
from src.kebele_pipeline import NoTemplateError, check_names
from src.ocr_for_land_certificate_document import Language


class VerificationService:
    @staticmethod
    def validate_image_metadata(image_file: UploadFile) -> None:
        """Ensures the uploaded file is a valid image type."""
        if image_file.content_type not in settings.ALLOWED_IMAGE_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Invalid file type '{image_file.content_type}' for "
                    f"'{image_file.filename}'. "
                    f"Allowed types: {', '.join(sorted(settings.ALLOWED_IMAGE_TYPES))}"
                ),
            )

    @staticmethod
    async def read_image(image_file: UploadFile) -> np.ndarray:
        """Read the upload once and decode it in memory."""
        data = await image_file.read()
        max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
        if len(data) > max_bytes:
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

    @staticmethod
    def require_template(kebele: str) -> None:
        """Fail fast, before any OCR, when the kebele has no name template."""
        try:
            template = load_template(kebele)
        except ValueError:
            template = None
        if template is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"There is no template for kebele '{kebele}' yet",
            )

    async def verify_loan(
        self,
        id_image: UploadFile,
        land_image: UploadFile,
        land_language: Language,
        kebele: str,
    ) -> NameCheckResponse:
        self.require_template(kebele)
        self.validate_image_metadata(id_image)
        self.validate_image_metadata(land_image)
        id_array = await self.read_image(id_image)
        land_array = await self.read_image(land_image)

        # OCR is CPU-heavy; run it off the event loop.
        try:
            result = await run_in_threadpool(
                check_names,
                id_image=id_array,
                land_image=land_array,
                kebele=kebele,
                land_language=land_language,
            )
        except NoTemplateError as err:  # template removed while the request ran
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(err)
            ) from err
        return NameCheckResponse.from_result(result, kebele)
