"""Version one internal API route aggregation."""

from fastapi import APIRouter

from src.modules.attachments.internal_routes import router as attachment_router
from src.modules.knowledge.internal_routes import agent_knowledge_router
from src.modules.knowledge.internal_routes import router as knowledge_router
from src.modules.workspaces.internal_routes import (
    agent_binding_router,
    agent_workspace_router,
    tauri_workspace_router,
)
from src.modules.workspaces.internal_routes import router as workspace_folder_intent_router

router = APIRouter(prefix="/api/internal/v1")
router.include_router(attachment_router)
router.include_router(knowledge_router)
router.include_router(agent_knowledge_router, include_in_schema=False)
router.include_router(workspace_folder_intent_router)
router.include_router(agent_binding_router)
router.include_router(tauri_workspace_router)
router.include_router(agent_workspace_router)
