from __future__ import annotations

import hashlib
import unicodedata
from dataclasses import replace
from pathlib import Path
from uuid import UUID

from src.modules.knowledge.artifacts.store import ArtifactStore, ArtifactStoreError, StagedSource
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.representation.formats import format_for_name


class LocalFileSourceError(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory) -> None:
        self.category = category
        super().__init__(category.value)


class LocalFileSource:
    def __init__(self, store: ArtifactStore) -> None:
        self.store = store

    def stage(self, job_id: UUID, selected_path: str) -> StagedSource:
        path = Path(selected_path)
        display_name = self.safe_display_name(selected_path)
        capability = format_for_name(path.name)
        if not display_name or capability is None:
            raise LocalFileSourceError(KnowledgeErrorCategory.UNSUPPORTED_FILE_TYPE)
        try:
            with path.open("rb") as source:
                prefix = source.read(65_536)
                if not prefix:
                    raise LocalFileSourceError(KnowledgeErrorCategory.FILE_EMPTY)
                source.seek(0)
                if not capability.signature(source, prefix):
                    raise LocalFileSourceError(KnowledgeErrorCategory.UNSUPPORTED_FILE_TYPE)
                source.seek(0)
                staged = self.store.stage_source(job_id, source, capability.extension)
        except LocalFileSourceError:
            raise
        except (OSError, ArtifactStoreError) as error:
            raise LocalFileSourceError(self.safe_error_category(error)) from None

        identity = hashlib.sha256(
            ("local_file\0" + unicodedata.normalize("NFC", display_name).casefold()).encode()
        ).hexdigest()
        return replace(
            staged,
            display_name=display_name,
            source_identity_sha256=identity,
            source_mime_type=capability.mime_type,
        )

    @staticmethod
    def safe_display_name(selected_path: str) -> str:
        name = unicodedata.normalize("NFC", Path(selected_path).name)
        return name[:255] if name else "file"

    @staticmethod
    def safe_error_category(error: OSError | ArtifactStoreError) -> KnowledgeErrorCategory:
        message = str(error)
        if "empty" in message:
            return KnowledgeErrorCategory.FILE_EMPTY
        if "exceeds" in message:
            return KnowledgeErrorCategory.SOURCE_EXCEEDS_LOCAL_LIMIT
        if "disk" in message or "space" in message:
            return KnowledgeErrorCategory.INSUFFICIENT_STORAGE
        if "changed" in message or "replaced" in message:
            return KnowledgeErrorCategory.FILE_CHANGED_DURING_COPY
        return KnowledgeErrorCategory.FILE_UNREADABLE
