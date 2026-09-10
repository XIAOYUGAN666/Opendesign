"""Version one public API route aggregation."""

from fastapi import APIRouter

from src.modules.projects.routes import router as project_router

router = APIRouter(prefix="/api/v1")
router.include_router(project_router)
