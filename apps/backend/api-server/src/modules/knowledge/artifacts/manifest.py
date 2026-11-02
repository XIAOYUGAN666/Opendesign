from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, BinaryIO

if TYPE_CHECKING:
    from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore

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


def _read_manifest(
    store: ArtifactStore, ids: ArtifactIds, name: str, expected_sha256: str
) -> tuple[ArtifactRecord, ...]:
    from src.modules.knowledge.artifacts.store import (
        _filesystem_path,
        _require_private_regular_file,
    )

    root = store.version_root(ids)
    path = root / "manifests" / name
    _require_private_regular_file(root, path)
    with _filesystem_path(path).open("rb") as source:
        data = source.read(8_000_001)
    if len(data) > 8_000_000 or hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError("publication manifest integrity failed")
    payload = json.loads(data)
    if (
        not isinstance(payload, dict)
        or set(payload) != {"artifacts", "schemaVersion"}
        or payload["schemaVersion"] != 1
    ):
        raise ValueError("invalid publication manifest")
    rows = payload["artifacts"]
    if not isinstance(rows, list):
        raise TypeError("invalid publication records")
    records = tuple(
        ArtifactRecord(
            PurePosixPath(row["relativePath"]),
            row["mediaType"],
            row["sourceStage"],
            row["sizeBytes"],
            row["sha256"],
        )
        for row in rows
    )
    if len({record.relative_path for record in records}) != len(records):
        raise ValueError("duplicate publication record")
    return records


def read_publication_manifest(
    store: ArtifactStore, ids: ArtifactIds, expected_sha256: str
) -> tuple[ArtifactRecord, ...]:
    return _read_manifest(store, ids, "publication.json", expected_sha256)


def write_publication_manifest(
    store: ArtifactStore,
    ids: ArtifactIds,
    source_manifest_sha256: str,
    records: tuple[ArtifactRecord, ...],
) -> ArtifactRecord:
    """Bind complete current artifacts without overwriting the intake manifest."""
    initial = _read_manifest(store, ids, "artifacts.json", source_manifest_sha256)
    by_path = {record.relative_path: record for record in initial}
    for record in records:
        prior = by_path.setdefault(record.relative_path, record)
        if prior.sha256 != record.sha256 or prior.size_bytes != record.size_bytes:
            raise ValueError("artifact ownership changed before publication")
    for record in by_path.values():
        with store.open_verified(store.reference(ids, record)) as source:
            source.read(1)
    from io import BytesIO

    return store.write_immutable(
        ids,
        PurePosixPath("manifests/publication.json"),
        BytesIO(ArtifactManifest(tuple(by_path.values())).to_bytes()),
    )
