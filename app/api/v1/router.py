from fastapi import APIRouter

from app.api.v1.endpoints import health, pipeline, templates

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(pipeline.router, tags=["Pipeline"])
api_router.include_router(templates.router)
