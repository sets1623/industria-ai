from fastapi import APIRouter

from app.api.v1.endpoints import (
    health,
    projects,
    datasets,
    annotations,
    ai_annotations,
    auth,
    assistant,
)

api_router = APIRouter()

api_router.include_router(health.router, tags=["health"])
api_router.include_router(projects.router, prefix="/projects", tags=["projects"])
api_router.include_router(datasets.router, prefix="/datasets", tags=["datasets"])
api_router.include_router(annotations.router, prefix="/annotations", tags=["annotations"])
api_router.include_router(
    ai_annotations.router,
    prefix="/ai-annotations",
    tags=["AI Auto Annotation"],
)
api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
api_router.include_router(assistant.router, prefix="/assistant", tags=["AI Assistant"])
