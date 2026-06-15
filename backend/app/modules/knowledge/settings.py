from __future__ import annotations

from app.modules.knowledge.storage.repository import KnowledgeRepository
from app.platform.config import AppSettings, SETTINGS


def knowledge_repository(settings: AppSettings = SETTINGS) -> KnowledgeRepository:
    return KnowledgeRepository(settings.admin_db_path)
