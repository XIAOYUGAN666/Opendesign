from __future__ import annotations

import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from langgraph_sdk import get_client

from app.attachments.storage import AttachmentStorage
from app.attachments.store import AttachmentStore
from app.knowledge.store import KnowledgeAdminStore
from app.runtime.config import SETTINGS


def admin_store() -> KnowledgeAdminStore:
    return KnowledgeAdminStore(SETTINGS.admin_db_path)


def knowledge_root() -> Path:
    return Path(os.getenv("DLUBAL_KNOWLEDGE_ROOT", str(SETTINGS.dlubal_knowledge_root)))


def attachment_store() -> AttachmentStore:
    return AttachmentStore(SETTINGS.attachment_db_path)


def attachment_storage() -> AttachmentStorage:
    return AttachmentStorage(SETTINGS.attachment_storage_root)


def langgraph_client():
    url = os.getenv("LANGGRAPH_API_URL", "http://127.0.0.1:2024").rstrip("/")
    return get_client(url=url)


def probe_http_url(url: str, timeout_seconds: float) -> dict[str, object]:
    request = Request(url, method="GET")
    try:
        with urlopen(request, timeout=min(timeout_seconds, 3.0)) as response:
            return {"ok": True, "url": url, "status_code": response.status}
    except HTTPError as exc:
        return {"ok": True, "url": url, "status_code": exc.code}
    except Exception as exc:  # noqa: BLE001 - admin endpoint should return diagnostics.
        return {"ok": False, "url": url, "error": str(exc)}
