"""API request and response models for the configurable pipeline."""

import base64
from typing import Literal

import cv2
import numpy as np
from pydantic import BaseModel, Field

from src.cv.templates import Document
from src.extraction.extract import FIELD_LABELS
from src.pipeline.runner import DocumentResult, RunResult

Status = Literal["passed", "failed", "needs_review"]
MAX_IMAGE_WIDTH = 1400  # downscale page images so responses stay small


def encode_png(image: np.ndarray, max_width: int = MAX_IMAGE_WIDTH) -> str:
    h, w = image.shape[:2]
    if w > max_width:
        image = cv2.resize(image, (max_width, round(h * max_width / w)))
    ok, buffer = cv2.imencode(".png", image)
    return base64.b64encode(buffer.tobytes()).decode("ascii")


class FieldResponse(BaseModel):
    field: str
    label: str
    value: str | None
    confidence: float
    source: str
    raw_text: str
    additional: list[str] = Field(default_factory=list, description="e.g. co-holders")


class RuleResponse(BaseModel):
    rule_name: str
    status: Status
    message: str
    found: str | None = None

    @classmethod
    def from_rule(cls, rule) -> "RuleResponse":
        return cls(
            rule_name=rule.rule_name,
            status=rule.status,
            message=rule.message,
            found=rule.found_value,
        )


class VerificationResponse(BaseModel):
    status: Status
    summary: str
    rules: list[RuleResponse]


class CropResponse(BaseModel):
    label: str
    image: str = Field(description="PNG, base64")


class DocumentResponse(BaseModel):
    fields: list[FieldResponse] = Field(
        description="Only the fields chosen as outputs ('field:<name>')"
    )
    verification: VerificationResponse | None
    images: dict[str, str] = Field(description="Output images (PNG, base64)")
    crops: list[CropResponse]
    ocr_text: list[dict]
    notes: list[str]

    @classmethod
    def from_result(
        cls, result: DocumentResult, outputs: list[str]
    ) -> "DocumentResponse":
        shown = [o.split(":", 1)[1] for o in outputs if o.startswith("field:")]
        verification = result.verification
        return cls(
            fields=[
                FieldResponse(
                    field=name,
                    label=FIELD_LABELS[name],
                    value=value.value,
                    confidence=round(value.confidence, 3),
                    source=value.source,
                    raw_text=value.raw_text,
                    additional=[n.full_name for n in value.additional],
                )
                for name in shown
                if (value := result.fields.get(name)) is not None
            ],
            verification=verification
            and VerificationResponse(
                status=verification.status,
                summary=verification.summary,
                rules=[RuleResponse.from_rule(r) for r in verification.rule_results],
            ),
            images={k: encode_png(v) for k, v in result.images.items()},
            crops=[
                CropResponse(label=label, image=encode_png(c))
                for label, c in result.crops
            ],
            ocr_text=result.ocr_text,
            notes=result.notes,
        )


class CrossResponse(BaseModel):
    status: Status
    checks: list[RuleResponse]


class RunResponse(BaseModel):
    status: Status | None = Field(description="Worst of all chosen checks")
    id_card: DocumentResponse | None
    land_certificate: DocumentResponse | None
    cross: CrossResponse | None

    @classmethod
    def from_result(
        cls, result: RunResult, outputs: dict[str, list[str]]
    ) -> "RunResponse":
        def document(r: DocumentResult | None, key: str):
            return r and DocumentResponse.from_result(r, outputs.get(key, []))

        return cls(
            status=result.status,
            id_card=document(result.id_card, Document.ID_CARD.value),
            land_certificate=document(
                result.land_certificate, Document.LAND_CERTIFICATE.value
            ),
            cross=result.cross
            and CrossResponse(
                status=result.cross.status,
                checks=[RuleResponse.from_rule(c) for c in result.cross.checks],
            ),
        )


class TemplateIn(BaseModel):
    name: str
    document: Document
    page_size: tuple[int, int]
    fields: dict[str, tuple[float, float, float, float]]
    overwrite: bool = False


class TemplateOut(BaseModel):
    name: str
    document: Document
    page_size: tuple[int, int]
    fields: dict[str, tuple[float, float, float, float]]


class RectifiedImage(BaseModel):
    image: str = Field(description="Rectified page, PNG, base64, full resolution")
    page_size: tuple[int, int]
    corners_found: bool
