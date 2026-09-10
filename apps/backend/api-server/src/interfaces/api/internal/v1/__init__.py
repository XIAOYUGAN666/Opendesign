"""Version one internal API route aggregation."""

from fastapi import APIRouter

from src.modules.projects.internal_routes import (
    router as workspace_folder_intent_router,
)
from src.modules.projects.internal_routes import (
    system_project_router,
)

router = APIRouter(prefix="/api/internal/v1")
router.include_router(workspace_folder_intent_router)
router.include_router(system_project_router)
