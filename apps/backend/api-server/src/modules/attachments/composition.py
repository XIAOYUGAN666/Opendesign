from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.infrastructure.config.settings import Settings
from src.modules.attachments.schemas import AttachmentPolicy
from src.modules.attachments.service import AttachmentService, ScopeValidator
from src.modules.attachments.store import AttachmentStore


def compose_attachments(
    sessions: async_sessionmaker[AsyncSession],
    root: Path,
    settings: Settings,
    validate_scope: ScopeValidator,
) -> AttachmentService:
    return AttachmentService(
        sessions,
        AttachmentStore(root / "attachments"),
        AttachmentPolicy(
            max_files_per_message=settings.attachment_max_files_per_message,
            max_file_bytes=settings.attachment_max_file_bytes,
            max_message_bytes=settings.attachment_max_message_bytes,
            unsealed_ttl_seconds=settings.attachment_unsealed_ttl_seconds,
        ),
        validate_scope,
    )
