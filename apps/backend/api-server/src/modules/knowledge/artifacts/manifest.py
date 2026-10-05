from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath
from typing import BinaryIO

from src.modules.knowledge.artifacts.path_policy import validate_relative_path

_CHUNK_BYTES = 1024 * 1024


@dataclass(frozen=True, slots=True)
class ArtifactRecord:
    relative_path: PurePosixPath
    media_type: str
    source_stage: str
    size_bytes: int
    sha256: str

    def __post_init__(self) -> None:
        validate_relative_path(self.relative_path)
        if self.size_bytes < 0 or len(self.sha256) != 64:
            raise ValueError("invalid artifact measurement")

    @classmethod
    def from_stream(
        cls,
        relative_path: PurePosixPath,
        media_type: str,
        source_stage: str,
        source: BinaryIO,
    ) -> ArtifactRecord:
        digest = hashlib.sha256()
        size = 0
        while chunk := source.read(_CHUNK_BYTES):
            digest.update(chunk)
            size += len(chunk)
        return cls(relative_path, media_type, source_stage, size, digest.hexdigest())

    def as_json(self) -> dict[str, object]:
        value = asdict(self)
        value["relativePath"] = str(value.pop("relative_path"))
        value["mediaType"] = value.pop("media_type")
        value["sourceStage"] = value.pop("source_stage")
        value["sizeBytes"] = value.pop("size_bytes")
        return value


@dataclass(frozen=True, slots=True)
class ArtifactManifest:
    artifacts: tuple[ArtifactRecord, ...]
    schema_version: int = 1

    def to_bytes(self) -> bytes:
        payload = {
            "artifacts": [
                item.as_json()
                for item in sorted(self.artifacts, key=lambda item: str(item.relative_path))
            ],
            "schemaVersion": self.schema_version,
        }
        return (
            json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
        ).encode()

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.to_bytes()).hexdigest()
