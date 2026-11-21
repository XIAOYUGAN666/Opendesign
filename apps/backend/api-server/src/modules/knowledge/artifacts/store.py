from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import re
import shutil
import stat
from collections.abc import AsyncIterable, Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO, Literal, cast
from uuid import UUID, uuid4

from src.modules.knowledge.artifacts.manifest import ArtifactManifest, ArtifactRecord
from src.modules.knowledge.artifacts.path_policy import ArtifactPathError, validate_relative_path

_CHUNK_BYTES = 1024 * 1024


class ArtifactStoreError(RuntimeError):
    pass


def _filesystem_path(path: Path) -> Path:
    if os.name != "nt":
        return path
    # Preserve the lexical path so lstat can observe a junction before resolution.
    rendered = os.path.abspath(path)
    if rendered.startswith("\\\\?\\"):
        return Path(rendered)
    if rendered.startswith("\\\\"):
        return Path("\\\\?\\UNC\\" + rendered[2:])
    return Path("\\\\?\\" + rendered)


@dataclass(frozen=True, slots=True)
class ArtifactIds:
    knowledge_base_id: UUID
    document_id: UUID
    version_id: UUID


@dataclass(frozen=True, slots=True)
class StagedSource:
    job_id: UUID
    path: Path
    suffix: str
    size_bytes: int
    sha256: str
    display_name: str = ""
    source_identity_sha256: str = ""
    source_mime_type: str = "application/octet-stream"


@dataclass(frozen=True, slots=True)
class ArtifactReference:
    ids: ArtifactIds
    relative_path: PurePosixPath
    size_bytes: int
    sha256: str


@dataclass(frozen=True, slots=True)
class VerifiedVisualAsset:
    media_type: Literal["image/png", "image/jpeg", "image/webp"]
    data: bytes

    def __repr__(self) -> str:
        return f"VerifiedVisualAsset(media_type={self.media_type!r}, data=<redacted>)"


class ArtifactStore:
    def __init__(
        self,
        root: Path,
        *,
        max_source_bytes: int,
        free_bytes: Callable[[Path], int] | None = None,
        reserve_multiplier: int = 4,
    ) -> None:
        if max_source_bytes < 1 or reserve_multiplier < 1:
            raise ValueError("artifact budgets must be positive")
        self.root = Path(os.path.abspath(root))
        if self.root.name.casefold() != "knowledge":
            raise ValueError("artifact root must be the dedicated knowledge directory")
        self.max_source_bytes = max_source_bytes
        self._free_bytes = free_bytes or (lambda path: shutil.disk_usage(path).free)
        self.reserve_multiplier = reserve_multiplier
        self._guard_owned_path(self.root)
        for name in ("artifacts", "staging", "quarantine"):
            self._guard_owned_path(self.root / name)
            _filesystem_path(self.root / name).mkdir(parents=True, exist_ok=True)

    def _guard_owned_path(self, target: Path, *, regular_file: bool = False) -> None:
        """Reject links before resolution, then require the target inside the corpus."""
        try:
            parts = target.relative_to(self.root.parent).parts
            current = self.root.parent
            for segment in (None, *parts):
                if segment is not None:
                    current /= segment
                try:
                    metadata = _filesystem_path(current).lstat()
                except FileNotFoundError:
                    if regular_file and current == target:
                        raise ArtifactStoreError("artifact file is unavailable") from None
                    continue
                if stat.S_ISLNK(metadata.st_mode) or getattr(
                    metadata, "st_file_attributes", 0
                ) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                    raise ArtifactStoreError("artifact path links are forbidden")
                if regular_file and current == target and not stat.S_ISREG(metadata.st_mode):
                    raise ArtifactStoreError("artifact is not a regular file")
            resolved_root = self.root.resolve()
            resolved_target = target.resolve()
            if resolved_target != resolved_root and resolved_root not in resolved_target.parents:
                raise ArtifactStoreError("artifact path escapes corpus")
        except (OSError, ValueError):
            raise ArtifactStoreError("artifact path unavailable") from None

    def version_root(self, ids: ArtifactIds) -> Path:
        return (
            self.root
            / "artifacts"
            / str(ids.knowledge_base_id)
            / str(ids.document_id)
            / str(ids.version_id)
        )

    def _source_size(self, source: BinaryIO) -> int | None:
        with suppress(OSError, AttributeError):
            current = source.tell()
            source.seek(0, os.SEEK_END)
            size = source.tell() - current
            source.seek(current)
            return size
        return None

    def _validate_source_handle(self, source: BinaryIO) -> os.stat_result | None:
        with suppress(OSError, AttributeError):
            metadata = os.fstat(source.fileno())
            if not stat.S_ISREG(metadata.st_mode):
                raise ArtifactStoreError("source must be a regular file")
            attributes = getattr(metadata, "st_file_attributes", 0)
            if attributes & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                raise ArtifactStoreError("source reparse points are forbidden")
            source_name = getattr(source, "name", None)
            if isinstance(source_name, (str, bytes, os.PathLike)):
                link_metadata = os.lstat(source_name)
                if stat.S_ISLNK(link_metadata.st_mode):
                    raise ArtifactStoreError("source links are forbidden")
                if (link_metadata.st_dev, link_metadata.st_ino) != (
                    metadata.st_dev,
                    metadata.st_ino,
                ):
                    raise ArtifactStoreError("source path was replaced")
            return metadata
        return None

    def stage_source(self, job_id: UUID, source: BinaryIO, suffix: str) -> StagedSource:
        normalized_suffix = suffix.lower()
        if (
            not normalized_suffix.startswith(".")
            or not normalized_suffix[1:].isalnum()
            or len(normalized_suffix) > 12
        ):
            raise ArtifactStoreError("invalid source suffix")
        before = self._validate_source_handle(source)
        expected = self._source_size(source)
        if expected is not None and expected > self.max_source_bytes:
            raise ArtifactStoreError("source exceeds local limit")
        if expected and self._free_bytes(self.root) < expected * self.reserve_multiplier:
            raise ArtifactStoreError("insufficient artifact disk budget")

        job_root = self.root / "staging" / str(job_id)
        job_root.mkdir(parents=True, exist_ok=True)
        partial = job_root / f"source-{uuid4().hex}.partial"
        staged = partial.with_suffix(".staged")
        digest = hashlib.sha256()
        size = 0
        try:
            with partial.open("xb") as target:
                while chunk := source.read(_CHUNK_BYTES):
                    size += len(chunk)
                    if size > self.max_source_bytes:
                        raise ArtifactStoreError("source exceeds local limit")
                    if self._free_bytes(self.root) < size * self.reserve_multiplier:
                        raise ArtifactStoreError("artifact disk exhausted during copy")
                    digest.update(chunk)
                    target.write(chunk)
                if size == 0:
                    raise ArtifactStoreError("source is empty")
                target.flush()
                os.fsync(target.fileno())
            after = self._validate_source_handle(source)
            if before is not None and after is not None:
                stable_fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns")
                if any(getattr(before, field) != getattr(after, field) for field in stable_fields):
                    raise ArtifactStoreError("source changed during copy")
            os.replace(partial, staged)
            return StagedSource(job_id, staged, normalized_suffix, size, digest.hexdigest())
        except Exception:
            partial.unlink(missing_ok=True)
            staged.unlink(missing_ok=True)
            raise

    async def stage_stream(
        self,
        job_id: UUID,
        chunks: AsyncIterable[bytes],
        suffix: str,
    ) -> StagedSource:
        normalized_suffix = suffix.lower()
        if (
            not normalized_suffix.startswith(".")
            or not normalized_suffix[1:].isalnum()
            or len(normalized_suffix) > 12
        ):
            raise ArtifactStoreError("invalid source suffix")
        job_root = self.root / "staging" / str(job_id)
        job_root.mkdir(parents=True, exist_ok=True)
        partial = job_root / f"source-{uuid4().hex}.partial"
        staged = partial.with_suffix(".staged")
        digest = hashlib.sha256()
        size = 0
        try:
            with partial.open("xb") as target:
                async for chunk in chunks:
                    size += len(chunk)
                    if size > self.max_source_bytes:
                        raise ArtifactStoreError("source exceeds local limit")
                    if self._free_bytes(self.root) < size * self.reserve_multiplier:
                        raise ArtifactStoreError("artifact disk exhausted during copy")
                    digest.update(chunk)
                    target.write(chunk)
                if size == 0:
                    raise ArtifactStoreError("source is empty")
                target.flush()
                os.fsync(target.fileno())
            os.replace(partial, staged)
            return StagedSource(job_id, staged, normalized_suffix, size, digest.hexdigest())
        except Exception:
            partial.unlink(missing_ok=True)
            staged.unlink(missing_ok=True)
            self._cleanup_staging_root(job_id)
            raise

    def commit_source(self, ids: ArtifactIds, staged: StagedSource) -> ArtifactRecord:
        expected_parent = (self.root / "staging" / str(staged.job_id)).resolve()
        if staged.path.resolve().parent != expected_parent or not staged.path.is_file():
            raise ArtifactStoreError("staged source is outside its job")
        destination = self.version_root(ids) / "source" / f"original{staged.suffix}"
        filesystem_destination = _filesystem_path(destination)
        if filesystem_destination.exists():
            if self._measure_path(filesystem_destination) != (
                staged.size_bytes,
                staged.sha256,
            ):
                raise ArtifactStoreError("immutable artifact already exists")
            _filesystem_path(staged.path).unlink(missing_ok=True)
            self._cleanup_staging_root(staged.job_id)
            return ArtifactRecord(
                PurePosixPath("source") / destination.name,
                mimetypes.guess_type(destination.name)[0] or "application/octet-stream",
                "source",
                staged.size_bytes,
                staged.sha256,
            )
        filesystem_destination.parent.mkdir(parents=True, exist_ok=True)
        self._publish_no_replace(_filesystem_path(staged.path), filesystem_destination)
        self._make_read_only(filesystem_destination)
        self._cleanup_staging_root(staged.job_id)
        return ArtifactRecord(
            PurePosixPath("source") / destination.name,
            mimetypes.guess_type(destination.name)[0] or "application/octet-stream",
            "source",
            staged.size_bytes,
            staged.sha256,
        )

    def write_immutable(
        self, ids: ArtifactIds, relative_name: PurePosixPath, data: BinaryIO
    ) -> ArtifactRecord:
        try:
            relative = validate_relative_path(relative_name)
        except ArtifactPathError as error:
            raise ArtifactStoreError(str(error)) from error
        if relative.parts[0] not in {
            "source",
            "mineru",
            "derived",
            "manifests",
            "canonical",
            "representations",
        }:
            raise ArtifactStoreError("artifact role is not allowed")
        root = self.version_root(ids)
        destination = root.joinpath(*relative.parts)
        self._guard_owned_path(destination)
        filesystem_destination = _filesystem_path(destination)
        filesystem_destination.parent.mkdir(parents=True, exist_ok=True)
        partial = filesystem_destination.with_name(f".{destination.name}.{uuid4().hex}.partial")
        digest = hashlib.sha256()
        size = 0
        try:
            with partial.open("xb") as target:
                while chunk := data.read(_CHUNK_BYTES):
                    size += len(chunk)
                    digest.update(chunk)
                    target.write(chunk)
                target.flush()
                os.fsync(target.fileno())
            if filesystem_destination.exists():
                if self._measure_path(filesystem_destination) != (
                    size,
                    digest.hexdigest(),
                ):
                    raise ArtifactStoreError("immutable artifact already exists")
                partial.unlink()
            else:
                try:
                    self._publish_no_replace(partial, filesystem_destination)
                except ArtifactStoreError:
                    if self._measure_path(filesystem_destination) != (
                        size,
                        digest.hexdigest(),
                    ):
                        raise
                    partial.unlink(missing_ok=True)
                self._make_read_only(filesystem_destination)
        except Exception:
            partial.unlink(missing_ok=True)
            raise
        return ArtifactRecord(
            relative,
            mimetypes.guess_type(destination.name)[0] or "application/octet-stream",
            relative.parts[0],
            size,
            digest.hexdigest(),
        )

    def reference(self, ids: ArtifactIds, record: ArtifactRecord) -> ArtifactReference:
        return ArtifactReference(ids, record.relative_path, record.size_bytes, record.sha256)

    def recover_immutable(
        self, ids: ArtifactIds, relative: PurePosixPath, *, max_bytes: int
    ) -> ArtifactReference | None:
        """Discover a committed private artifact when an operation journal was interrupted."""
        relative = validate_relative_path(relative)
        path = self.version_root(ids).joinpath(*relative.parts)
        self._guard_owned_path(path)
        if not _filesystem_path(path).exists():
            return None
        _require_private_regular_file(self.version_root(ids), path)
        if _filesystem_path(path).stat().st_size > max_bytes:
            raise ArtifactStoreError("recovery artifact exceeds byte budget")
        size, digest = self._measure_path(path)
        return ArtifactReference(ids, relative, size, digest)

    def read_manifest(
        self, ids: ArtifactIds, relative: PurePosixPath, expected_sha256: str, *, max_bytes: int
    ) -> tuple[bytes, ArtifactReference]:
        """Read private manifest bytes through the same scoped file guards."""
        if max_bytes < 1:
            raise ArtifactStoreError("invalid manifest byte budget")
        relative = validate_relative_path(relative)
        if relative.parts[0] != "manifests" or relative.suffix != ".json":
            raise ArtifactStoreError("invalid manifest role")
        path = self.version_root(ids).joinpath(*relative.parts)
        self._guard_owned_path(path)
        _require_private_regular_file(self.version_root(ids), path)
        try:
            size = _filesystem_path(path).stat().st_size
            if size > max_bytes:
                raise ArtifactStoreError("manifest exceeds byte budget")
            reference = ArtifactReference(ids, relative, size, expected_sha256)
            with self.open_verified(reference) as source:
                data = source.read(max_bytes + 1)
            if len(data) != size or hashlib.sha256(data).hexdigest() != expected_sha256:
                raise ArtifactStoreError("manifest changed during read")
            return data, reference
        except OSError:
            raise ArtifactStoreError("manifest unavailable") from None

    def discard_staged(self, staged: StagedSource) -> None:
        expected_parent = (self.root / "staging" / str(staged.job_id)).resolve()
        if staged.path.resolve().parent != expected_parent:
            raise ArtifactStoreError("staged source is outside its job")
        _filesystem_path(staged.path).unlink(missing_ok=True)
        self._cleanup_staging_root(staged.job_id)

    def _cleanup_staging_root(self, job_id: UUID) -> None:
        with suppress(OSError):
            _filesystem_path(self.root / "staging" / str(job_id)).rmdir()

    def discard_job_staging(
        self, job_id: UUID, *, preserve_embedding_batches: bool = False
    ) -> None:
        candidate = self.root / "staging" / str(job_id)
        self._guard_owned_path(candidate)
        staging_root = (self.root / "staging").resolve()
        candidate = staging_root / str(job_id)
        if candidate.is_symlink():
            raise ArtifactStoreError("staging root links are forbidden")
        job_root = candidate.resolve()
        if job_root != candidate or job_root.parent != staging_root:
            raise ArtifactStoreError("staging root is not job-owned")
        native_root = _filesystem_path(job_root)
        if not native_root.exists():
            return
        if preserve_embedding_batches:
            for child in native_root.iterdir():
                if child.name == "embedding-batches":
                    continue
                self._guard_owned_path(job_root / child.name)
                if child.is_dir():
                    shutil.rmtree(child)
                else:
                    child.unlink()
        else:
            shutil.rmtree(native_root)

    def stale_staging_job_ids(self, stale_before: datetime) -> frozenset[UUID]:
        cutoff = stale_before.timestamp()
        job_ids: set[UUID] = set()
        for candidate in _filesystem_path(self.root / "staging").iterdir():
            try:
                job_id = UUID(candidate.name)
                metadata = candidate.lstat()
            except (OSError, ValueError):
                continue
            if (
                stat.S_ISDIR(metadata.st_mode)
                and not stat.S_ISLNK(metadata.st_mode)
                and metadata.st_mtime <= cutoff
            ):
                job_ids.add(job_id)
        return frozenset(job_ids)

    def quarantine_unowned_staging(
        self,
        candidates: frozenset[UUID],
        owned_job_ids: frozenset[UUID],
    ) -> int:
        quarantined = 0
        for job_id in candidates - owned_job_ids:
            source = _filesystem_path(self.root / "staging" / str(job_id))
            if not source.is_dir() or source.is_symlink():
                continue
            destination = _filesystem_path(
                self.root / "quarantine" / f"staging-{job_id}-{uuid4().hex}"
            )
            try:
                os.replace(source, destination)
            except FileNotFoundError:
                continue
            quarantined += 1
        return quarantined

    def write_manifest(
        self, ids: ArtifactIds, records: tuple[ArtifactRecord, ...]
    ) -> ArtifactRecord:
        return self.write_immutable(
            ids,
            PurePosixPath("manifests/artifacts.json"),
            BytesIO(ArtifactManifest(records).to_bytes()),
        )

    def open_published(self, reference: ArtifactReference) -> BinaryIO:
        """Open a published artifact by its server-owned reference without scanning its bytes."""
        relative = validate_relative_path(reference.relative_path)
        path = self.version_root(reference.ids).joinpath(*relative.parts)
        self._guard_owned_path(path, regular_file=True)
        source = _filesystem_path(path).open("rb")
        try:
            metadata = os.fstat(source.fileno())
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_size != reference.size_bytes:
                raise ArtifactStoreError("published artifact size or file type changed")
            return source
        except Exception:
            source.close()
            raise

    def open_verified(self, reference: ArtifactReference) -> BinaryIO:
        source = self.open_published(reference)
        digest = hashlib.sha256()
        size = 0
        try:
            while chunk := source.read(_CHUNK_BYTES):
                size += len(chunk)
                digest.update(chunk)
            if size != reference.size_bytes or digest.hexdigest() != reference.sha256:
                raise ArtifactStoreError("artifact integrity check failed")
            source.seek(0)
            return source
        except Exception:
            source.close()
            raise

    def verified_path(self, reference: ArtifactReference) -> Path:
        """Provide an SDK-compatible path after streaming scoped integrity checks."""
        relative = validate_relative_path(reference.relative_path)
        with self.open_verified(reference):
            pass
        return _filesystem_path(self.version_root(reference.ids).joinpath(*relative.parts))

    def read_visual_asset(
        self,
        ids: ArtifactIds,
        relative_path: str,
        *,
        expected_manifest_sha256: str,
        expected_asset_sha256: str,
        max_bytes: int,
    ) -> VerifiedVisualAsset:
        """Bounded manifest-authorized visual read with no path or bytes in errors."""

        if max_bytes < 1:
            raise ArtifactStoreError("invalid visual byte budget")
        try:
            relative = validate_relative_path(relative_path)
        except ArtifactPathError:
            raise ArtifactStoreError("invalid visual asset reference") from None
        version_root = self.version_root(ids)
        manifest_path = version_root / "manifests" / "publication.json"
        asset_path = version_root.joinpath(*relative.parts)
        self._guard_owned_path(manifest_path)
        self._guard_owned_path(asset_path)
        _require_private_regular_file(version_root, manifest_path)
        _require_private_regular_file(version_root, asset_path)
        try:
            with _filesystem_path(manifest_path).open("rb") as source:
                manifest_bytes = source.read(8_000_001)
            if (
                len(manifest_bytes) > 8_000_000
                or hashlib.sha256(manifest_bytes).hexdigest() != expected_manifest_sha256
            ):
                raise ArtifactStoreError("visual manifest integrity failed")
            payload = json.loads(manifest_bytes)
            records = payload.get("artifacts") if isinstance(payload, dict) else None
            if not isinstance(records, list):
                raise ArtifactStoreError("visual manifest invalid")
            matches = [
                item
                for item in records
                if isinstance(item, dict) and item.get("relativePath") == str(relative)
            ]
            if len(matches) != 1:
                raise ArtifactStoreError("visual asset is not manifest-authorized")
            record = matches[0]
            media_type = record.get("mediaType")
            if (
                media_type not in {"image/png", "image/jpeg", "image/webp"}
                or record.get("sha256") != expected_asset_sha256
                or not isinstance(record.get("sizeBytes"), int)
                or not 0 < record["sizeBytes"] <= max_bytes
            ):
                raise ArtifactStoreError("visual asset contract invalid")
            with _filesystem_path(asset_path).open("rb") as source:
                data = source.read(max_bytes + 1)
            if (
                len(data) != record["sizeBytes"]
                or hashlib.sha256(data).hexdigest() != expected_asset_sha256
                or _visual_mime(data) != media_type
            ):
                raise ArtifactStoreError("visual asset integrity failed")
            return VerifiedVisualAsset(
                media_type=cast(Literal["image/png", "image/jpeg", "image/webp"], media_type),
                data=data,
            )
        except ArtifactStoreError:
            raise
        except (OSError, ValueError, TypeError):
            raise ArtifactStoreError("visual asset unavailable") from None

    def delete_version_tree(self, ids: ArtifactIds) -> None:
        self._guard_owned_path(self.version_root(ids))
        artifacts_root = (self.root / "artifacts").resolve()
        target = self.version_root(ids).resolve()
        expected = (
            artifacts_root / str(ids.knowledge_base_id) / str(ids.document_id) / str(ids.version_id)
        )
        if target != expected or target == artifacts_root or artifacts_root not in target.parents:
            raise ArtifactStoreError("invalid version deletion target")
        filesystem_target = _filesystem_path(target)
        if filesystem_target.exists():
            try:
                shutil.rmtree(filesystem_target, onexc=self._remove_read_only)
            except FileNotFoundError:
                # Another authorized document/base deletion may own this root.
                # Missing children alone do not prove the whole root is absent.
                pass
        self.require_version_tree_absent(ids)

    def require_version_tree_absent(self, ids: ArtifactIds) -> None:
        target = self.version_root(ids)
        self._guard_owned_path(target)
        if _filesystem_path(target).exists():
            raise ArtifactStoreError("artifact deletion is incomplete")

    def require_job_staging_absent(
        self, operation_id: UUID, *, preserve_embedding_batches: bool = False
    ) -> None:
        target = self.root / "staging" / str(operation_id)
        self._guard_owned_path(target)
        native_target = _filesystem_path(target)
        if native_target.exists() and (
            not preserve_embedding_batches
            or any(child.name != "embedding-batches" for child in native_target.iterdir())
        ):
            raise ArtifactStoreError("staging deletion is incomplete")

    def delete_reserved_embedding_batches(
        self, operation_id: UUID, batch_names: tuple[str, ...]
    ) -> None:
        """Delete only durable owner-selected cache names, never infer orphan trust."""
        if not isinstance(operation_id, UUID) or any(
            not isinstance(name, str) or re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", name) is None
            for name in batch_names
        ):
            raise ArtifactStoreError("invalid reserved cache identity")
        root = self.root / "staging" / str(operation_id) / "embedding-batches"
        self._guard_owned_path(root)
        directory = _filesystem_path(root)
        if not directory.exists():
            return
        names = set(batch_names)
        partials = tuple(
            re.compile(r"\." + re.escape(name) + r"\.[0-9a-f]{32}\.partial") for name in names
        )

        def selected(name: str) -> bool:
            return name in {f"{value}.json" for value in names} or any(
                p.fullmatch(name) for p in partials
            )

        for target in directory.iterdir():
            if selected(target.name):
                lexical_target = root / target.name
                self._guard_owned_path(lexical_target)
                _require_private_regular_file(self.root, lexical_target)
                _filesystem_path(lexical_target).unlink(missing_ok=True)
        if any(selected(target.name) for target in directory.iterdir()):
            raise ArtifactStoreError("reserved cache deletion is incomplete")

    @staticmethod
    def _make_read_only(path: Path) -> None:
        path.chmod(stat.S_IREAD)

    @staticmethod
    def _publish_no_replace(source: Path, destination: Path) -> None:
        try:
            os.link(source, destination)
        except FileExistsError as error:
            raise ArtifactStoreError("immutable artifact already exists") from error
        source.unlink()

    @staticmethod
    def _measure_path(path: Path) -> tuple[int, str]:
        digest = hashlib.sha256()
        size = 0
        with path.open("rb") as source:
            while chunk := source.read(_CHUNK_BYTES):
                size += len(chunk)
                digest.update(chunk)
        return size, digest.hexdigest()

    @staticmethod
    def _remove_read_only(function: Callable[..., Any], path: str, error: BaseException) -> None:
        if isinstance(error, FileNotFoundError):
            return
        try:
            Path(path).chmod(stat.S_IWRITE)
            function(path)
        except FileNotFoundError:
            # A concurrent exact-root removal can win between chmod and retry.
            # delete_version_tree verifies guarded root absence after rmtree.
            return


def _require_private_regular_file(version_root: Path, target: Path) -> None:
    try:
        current = version_root
        parts = target.relative_to(version_root).parts
        for segment in (None, *parts):
            if segment is not None:
                current /= segment
            metadata = _filesystem_path(current).lstat()
            if stat.S_ISLNK(metadata.st_mode) or getattr(
                metadata, "st_file_attributes", 0
            ) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                raise ArtifactStoreError("visual asset links are forbidden")
        if not stat.S_ISREG(metadata.st_mode) or _filesystem_path(target).resolve(
            strict=True
        ).parent != _filesystem_path(target.parent).resolve(strict=True):
            raise ArtifactStoreError("visual asset is not a regular contained file")
    except (OSError, ValueError):
        raise ArtifactStoreError("visual asset unavailable") from None


def _visual_mime(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    return None
