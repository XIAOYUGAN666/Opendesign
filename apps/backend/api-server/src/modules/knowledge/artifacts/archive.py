from __future__ import annotations

import hashlib
import mimetypes
import os
import shutil
import stat
import zipfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from uuid import UUID

from src.modules.knowledge.artifacts.manifest import ArtifactRecord
from src.modules.knowledge.artifacts.path_policy import ArtifactPathError, validate_relative_path
from src.modules.knowledge.provider_policy import ArchivePolicy

_CHUNK_BYTES = 1024 * 1024


class ArchiveExtractionError(RuntimeError):
    pass


def _filesystem_path(path: Path) -> Path:
    if os.name != "nt":
        return path
    rendered = str(path.resolve())
    if rendered.startswith("\\\\"):
        return Path("\\\\?\\UNC\\" + rendered[2:])
    return Path("\\\\?\\" + rendered)


class SafeArchiveExtractor:
    def __init__(
        self,
        knowledge_root: Path,
        policy: ArchivePolicy,
        *,
        free_bytes: Callable[[Path], int] | None = None,
    ) -> None:
        self.root = knowledge_root.resolve()
        if self.root.name.casefold() != "knowledge":
            raise ValueError("archive root must be the dedicated knowledge directory")
        self.policy = policy
        self._free_bytes = free_bytes or (lambda path: shutil.disk_usage(path).free)
        (self.root / "staging").mkdir(parents=True, exist_ok=True)
        (self.root / "quarantine").mkdir(parents=True, exist_ok=True)

    def _validate(
        self, archive: zipfile.ZipFile
    ) -> tuple[tuple[zipfile.ZipInfo, PurePosixPath], ...]:
        infos = archive.infolist()
        if len(infos) > self.policy.max_entries:
            raise ArchiveExtractionError("archive entry limit exceeded")
        seen: set[str] = set()
        total = 0
        validated: list[tuple[zipfile.ZipInfo, PurePosixPath]] = []
        for info in infos:
            if info.flag_bits & 0x1:
                raise ArchiveExtractionError("encrypted archives are forbidden")
            try:
                relative = validate_relative_path(
                    info.filename.rstrip("/"), seen=seen, max_depth=self.policy.max_path_depth
                )
            except ArtifactPathError as error:
                raise ArchiveExtractionError(str(error)) from error
            unix_mode = info.external_attr >> 16
            file_type = stat.S_IFMT(unix_mode)
            if file_type not in {0, stat.S_IFREG, stat.S_IFDIR}:
                raise ArchiveExtractionError("archive special files are forbidden")
            if info.is_dir():
                continue
            if info.file_size > self.policy.max_single_entry_bytes:
                raise ArchiveExtractionError("archive entry limit exceeded")
            total += info.file_size
            if total > self.policy.max_total_expanded_bytes:
                raise ArchiveExtractionError("archive expansion limit exceeded")
            ratio = info.file_size / max(1, info.compress_size)
            if ratio > self.policy.max_compression_ratio:
                raise ArchiveExtractionError("archive compression ratio exceeded")
            validated.append((info, relative))
        return tuple(validated)

    def extract(self, archive: Path, destination: Path) -> tuple[ArtifactRecord, ...]:
        staging_root = (self.root / "staging").resolve()
        destination = destination.resolve()
        if staging_root not in destination.parents:
            raise ArchiveExtractionError("archive destination must be job-owned staging")
        relative_to_staging = destination.relative_to(staging_root)
        if len(relative_to_staging.parts) < 2:
            raise ArchiveExtractionError("archive destination must include job and role")
        job_name = relative_to_staging.parts[0]
        try:
            UUID(job_name)
        except ValueError as error:
            raise ArchiveExtractionError("archive staging owner must be a job UUID") from error
        job_root = staging_root / job_name
        try:
            with zipfile.ZipFile(archive) as source:
                validated = self._validate(source)
                required_bytes = sum(info.file_size for info, _relative in validated)
                if self._free_bytes(self.root) < required_bytes:
                    raise ArchiveExtractionError("insufficient archive extraction space")
                filesystem_destination = _filesystem_path(destination)
                filesystem_destination.mkdir(parents=True, exist_ok=False)
                records: list[ArtifactRecord] = []
                total_live = 0
                for info, relative in validated:
                    target = _filesystem_path(destination.joinpath(*relative.parts))
                    target.parent.mkdir(parents=True, exist_ok=True)
                    digest = hashlib.sha256()
                    size = 0
                    with source.open(info) as member, target.open("xb") as output:
                        while chunk := member.read(_CHUNK_BYTES):
                            size += len(chunk)
                            total_live += len(chunk)
                            if (
                                size > self.policy.max_single_entry_bytes
                                or total_live > self.policy.max_total_expanded_bytes
                            ):
                                raise ArchiveExtractionError(
                                    "archive live expansion limit exceeded"
                                )
                            digest.update(chunk)
                            output.write(chunk)
                        output.flush()
                        os.fsync(output.fileno())
                    if size != info.file_size:
                        raise ArchiveExtractionError("archive member size mismatch")
                    records.append(
                        ArtifactRecord(
                            relative,
                            mimetypes.guess_type(str(relative))[0] or "application/octet-stream",
                            "mineru",
                            size,
                            digest.hexdigest(),
                        )
                    )
                return tuple(records)
        except (ArchiveExtractionError, zipfile.BadZipFile, OSError) as error:
            filesystem_job_root = _filesystem_path(job_root)
            if filesystem_job_root.exists():
                quarantine = _filesystem_path(self.root / "quarantine" / job_name)
                if quarantine.exists():
                    shutil.rmtree(filesystem_job_root)
                else:
                    os.replace(filesystem_job_root, quarantine)
            if isinstance(error, ArchiveExtractionError):
                raise
            raise ArchiveExtractionError("archive extraction failed") from error
