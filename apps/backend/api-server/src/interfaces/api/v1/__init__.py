"""Version one public API route aggregation."""

from fastapi import APIRouter

from src.modules.attachments.routes import router as attachment_router
from src.modules.knowledge.routes import router as knowledge_router
from src.modules.projects.routes import router as project_router

router = APIRouter(prefix="/api/v1")
router.include_router(attachment_router)
router.include_router(knowledge_router)
router.include_router(project_router)
