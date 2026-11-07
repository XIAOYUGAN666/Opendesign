from __future__ import annotations

import asyncio
import json
import shutil
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path, PurePosixPath
from random import SystemRandom
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.archive import ArchiveExtractionError, SafeArchiveExtractor
from src.modules.knowledge.artifacts.manifest import ArtifactManifest, ArtifactRecord
from src.modules.knowledge.artifacts.path_policy import ArtifactPathError, validate_relative_path
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactReference,
    ArtifactStore,
    ArtifactStoreError,
    _filesystem_path,
)
from src.modules.knowledge.composition import MinerUPort
from src.modules.knowledge.enums import IngestionStage, KnowledgeErrorCategory, SourceKind
from src.modules.knowledge.ingestion.checkpoints import (
    CheckpointArtifact,
    load_operation_checkpoint,
    write_operation_checkpoint,
)
from src.modules.knowledge.ingestion.sources.url import PublicWebPageSource
from src.modules.knowledge.integrations.mineru import (
    MinerUProviderError,
    MinerUState,
    MinerUStatus,
    MinerUSubmission,
    SourceSegmentInput,
)
from src.modules.knowledge.models import KnowledgeIngestionJob
from src.modules.knowledge.provider_policy import ARCHIVE_POLICY


class MinerUStageError(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory) -> None:
        self.category = category
        super().__init__(category.value)


@dataclass(frozen=True, slots=True)
class MinerUStageResult:
    manifest_sha256: str
    records: tuple[ArtifactRecord, ...]


class MinerUParseStage:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        store: ArtifactStore,
        mineru: MinerUPort,
        *,
        max_polls: int = 120,
        poll_interval_seconds: float = 2.0,
        deadline_seconds: float = 600.0,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_polls < 1 or poll_interval_seconds < 0 or deadline_seconds <= 0:
            raise ValueError("poll budget must be positive")
        self.session_factory = session_factory
        self.store = store
        self.mineru = mineru
        self.max_polls = max_polls
        self.poll_interval_seconds = poll_interval_seconds
        self.deadline_seconds = deadline_seconds
        self.sleeper = sleeper
        self.clock = clock
        self._jitter = SystemRandom()

    async def run_files(
        self,
        job_id: UUID,
        ids: ArtifactIds,
        segments: tuple[SourceSegmentInput, ...],
        *,
        generation: UUID | None = None,
    ) -> MinerUStageResult:
        if not segments:
            raise ValueError("at least one source segment is required")
        return await self._run(
            job_id, ids, tuple((item, False) for item in segments), generation=generation
        )

    async def run_webpage(
        self,
        job_id: UUID,
        ids: ArtifactIds,
        source: PublicWebPageSource,
        *,
        generation: UUID | None = None,
    ) -> MinerUStageResult:
        return await self._run(job_id, ids, ((source, True),), generation=generation)

    async def resume(
        self,
        job_id: UUID,
        ids: ArtifactIds,
        *,
        segments: tuple[SourceSegmentInput, ...] | None = None,
        generation: UUID | None = None,
    ) -> MinerUStageResult:
        job = await self._load(job_id, generation)
        if (
            job.knowledge_base_id != ids.knowledge_base_id
            or job.document_id != ids.document_id
            or job.candidate_canonical_id != ids.version_id
        ):
            raise MinerUStageError(KnowledgeErrorCategory.MINERU_PARSE_FAILED)
        if job.source_kind != SourceKind.WEB_PAGE:
            # The caller reloads the complete prepared manifest through the
            # existing verified source loader; a partial submission journal is
            # never an authoritative source inventory.
            if segments is None:
                raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
            return await self._run(
                job_id, ids, tuple((s, False) for s in segments), generation=job.generation
            )
        if segments is not None:
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
        if job.stage == IngestionStage.ARTIFACTS_SAVED:
            expected = self._webpage_data_ids(job)
            return self._restored_result(job, ids, expected_data_ids=expected)
        if job.stage not in {
            IngestionStage.MINERU_SUBMITTED,
            IngestionStage.MINERU_PROCESSING,
            IngestionStage.RETRYABLE_FAILED,
        }:
            raise MinerUStageError(KnowledgeErrorCategory.MINERU_PARSE_FAILED)
        submissions = self._restore_submissions(job.provider_request_ids_json)
        if set(submissions) != self._webpage_data_ids(job):
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
        all_records: list[ArtifactRecord] = []
        try:
            for submission in submissions.values():
                await self._wait(job_id, submission, job.generation)
                await self._load(job_id, job.generation)
                html_source = PurePosixPath(job.display_name).suffix.casefold() in {
                    ".html",
                    ".htm",
                }
                all_records.extend(
                    await self._save_segment(
                        job_id,
                        ids,
                        submission,
                        submission.kind == "url" or html_source,
                    )
                )
            manifest = ArtifactManifest(tuple(all_records))
            manifest_record = self.store.write_immutable(
                ids,
                PurePosixPath("manifests/mineru.json"),
                BytesIO(manifest.to_bytes()),
            )
            all_records.append(manifest_record)
            await self._persist_saved(
                job_id, manifest_record.sha256, tuple(all_records), job.generation
            )
            # _save_segment removes only its exact scratch directory. Other
            # operation-owned caches/recovery evidence remain for their owner.
            return MinerUStageResult(manifest_record.sha256, tuple(all_records))
        except MinerUProviderError as error:
            await self._persist_failure(job_id, error.category, job.generation)
            raise MinerUStageError(error.category) from None
        except (ArchiveExtractionError, ArtifactStoreError, OSError):
            category = KnowledgeErrorCategory.MINERU_OUTPUT_INVALID
            await self._persist_failure(job_id, category, job.generation)
            raise MinerUStageError(category) from None

    async def _run(
        self,
        job_id: UUID,
        ids: ArtifactIds,
        sources: tuple[tuple[SourceSegmentInput | PublicWebPageSource, bool], ...],
        *,
        generation: UUID | None = None,
    ) -> MinerUStageResult:
        job = await self._load(job_id, generation)
        if (
            job.knowledge_base_id != ids.knowledge_base_id
            or job.document_id != ids.document_id
            or job.candidate_canonical_id != ids.version_id
        ):
            raise MinerUStageError(KnowledgeErrorCategory.MINERU_PARSE_FAILED)
        expected_data_ids = self._expected_sources(job, sources)
        submissions = self._restore_submissions(job.provider_request_ids_json)
        raw_submissions = job.provider_request_ids_json.get("mineru", {})
        if (
            not isinstance(raw_submissions, dict)
            or len(raw_submissions) != len(submissions)
            or not set(submissions) <= expected_data_ids
            or any(key != value.data_id for key, value in submissions.items())
        ):
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
        if job.stage == IngestionStage.ARTIFACTS_SAVED:
            if set(submissions) != expected_data_ids:
                raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
            return self._restored_result(job, ids, expected_data_ids=expected_data_ids)
        if job.stage not in {
            IngestionStage.SOURCE_PREPARED,
            IngestionStage.MINERU_SUBMITTED,
            IngestionStage.MINERU_PROCESSING,
            IngestionStage.RETRYABLE_FAILED,
        }:
            raise MinerUStageError(KnowledgeErrorCategory.MINERU_PARSE_FAILED)

        if job.stage != IngestionStage.SOURCE_PREPARED and not submissions:
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
        all_records: list[ArtifactRecord] = []
        try:
            for source, is_webpage in sources:
                await self._load(job_id, job.generation)
                data_id = self._data_id(source)
                submission = submissions.get(data_id)
                if submission is None:
                    submission = (
                        await self.mineru.submit_webpage(source)
                        if isinstance(source, PublicWebPageSource)
                        else await self.mineru.submit_file(source)
                    )
                    if submission.data_id != data_id:
                        raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
                    submissions[data_id] = submission
                    await self._persist_submitted(job_id, submissions, job.generation)
                await self._wait(job_id, submission, job.generation)
                await self._load(job_id, job.generation)
                html_file = isinstance(source, SourceSegmentInput) and source.model == "html"
                records = await self._save_segment(
                    job_id,
                    ids,
                    submission,
                    is_webpage or html_file,
                )
                all_records.extend(records)
            if set(submissions) != expected_data_ids:
                raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
            manifest = ArtifactManifest(tuple(all_records))
            manifest_record = self.store.write_immutable(
                ids,
                PurePosixPath("manifests/mineru.json"),
                BytesIO(manifest.to_bytes()),
            )
            all_records.append(manifest_record)
            await self._persist_saved(
                job_id, manifest_record.sha256, tuple(all_records), job.generation
            )
            # _save_segment removes only its exact scratch directory. Other
            # operation-owned caches/recovery evidence remain for their owner.
            return MinerUStageResult(manifest_record.sha256, tuple(all_records))
        except MinerUProviderError as error:
            await self._persist_failure(job_id, error.category, job.generation)
            raise MinerUStageError(error.category) from None
        except (ArchiveExtractionError, ArtifactStoreError, OSError):
            category = KnowledgeErrorCategory.MINERU_OUTPUT_INVALID
            await self._persist_failure(job_id, category, job.generation)
            raise MinerUStageError(category) from None

    async def _wait(
        self, job_id: UUID, submission: MinerUSubmission, generation: UUID
    ) -> MinerUStatus:
        deadline = self.clock() + self.deadline_seconds
        for _ in range(self.max_polls):
            if self.clock() >= deadline:
                break
            await self._load(job_id, generation)
            status = await self.mineru.poll(submission)
            if status.state is MinerUState.SUCCEEDED:
                return status
            await self._persist_processing(job_id, status.progress, generation)
            if self.poll_interval_seconds:
                jitter = self._jitter.uniform(0, min(1.0, self.poll_interval_seconds * 0.25))
                await self.sleeper(self.poll_interval_seconds + jitter)
        raise MinerUProviderError(KnowledgeErrorCategory.MINERU_UNAVAILABLE)

    async def _save_segment(
        self,
        job_id: UUID,
        ids: ArtifactIds,
        submission: MinerUSubmission,
        is_webpage: bool,
    ) -> tuple[ArtifactRecord, ...]:
        work = self.store.root / "staging" / str(job_id) / f"mineru-{uuid4().hex}"
        artifact_set = await self.mineru.save_all(submission, work / "download")
        extracted = work / "extracted"
        extracted_records = SafeArchiveExtractor(self.store.root, ARCHIVE_POLICY).extract(
            artifact_set.raw_archive, extracted
        )
        self._validate_output(extracted, extracted_records, is_webpage=is_webpage)
        prefix = PurePosixPath("mineru") / submission.data_id
        records: list[ArtifactRecord] = []
        with _filesystem_path(artifact_set.raw_archive).open("rb") as source:
            records.append(self.store.write_immutable(ids, prefix / "raw-result.zip", source))
        for measured in extracted_records:
            path = extracted.joinpath(*measured.relative_path.parts)
            with _filesystem_path(path).open("rb") as source:
                records.append(
                    self.store.write_immutable(
                        ids,
                        prefix / "extracted" / measured.relative_path,
                        source,
                    )
                )
        shutil.rmtree(_filesystem_path(work))
        return tuple(records)

    @staticmethod
    def _validate_output(
        extracted: Path,
        records: tuple[ArtifactRecord, ...],
        *,
        is_webpage: bool,
    ) -> None:
        names = {record.relative_path.name for record in records}
        if is_webpage:
            required = {"full.md", "main.html"}
            valid = required <= names
        else:
            content_records = tuple(
                record
                for record in records
                if record.relative_path.name.endswith("_content_list.json")
                or record.relative_path.name == "content_list.json"
            )
            valid = any(name.endswith(".md") for name in names) and len(content_records) == 1
            if valid:
                MinerUParseStage._validate_content_references(
                    extracted, content_records[0].relative_path
                )
        if not valid or any(
            not _filesystem_path(extracted.joinpath(*item.relative_path.parts)).is_file()
            for item in records
        ):
            raise ArchiveExtractionError("required MinerU output is incomplete")

    @staticmethod
    def _validate_content_references(extracted: Path, content_path: PurePosixPath) -> None:
        try:
            payload = json.loads(
                _filesystem_path(extracted.joinpath(*content_path.parts)).read_text("utf-8")
            )
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ArchiveExtractionError("MinerU content list is invalid") from error
        if not isinstance(payload, list) or not payload:
            raise ArchiveExtractionError("MinerU content list is empty")
        for block in payload:
            if not isinstance(block, dict):
                raise ArchiveExtractionError("MinerU content block is invalid")
            for key in ("img_path", "image_path", "asset_path"):
                reference = block.get(key)
                if not isinstance(reference, str) or not reference:
                    continue
                try:
                    relative = validate_relative_path(reference)
                except ArtifactPathError as error:
                    raise ArchiveExtractionError("MinerU asset reference is invalid") from error
                target = _filesystem_path(
                    extracted.joinpath(*content_path.parent.parts, *relative.parts)
                )
                if not target.is_file() or target.stat().st_size == 0:
                    raise ArchiveExtractionError("MinerU asset reference is missing")

    async def _load(self, job_id: UUID, generation: UUID | None = None) -> KnowledgeIngestionJob:
        async with self.session_factory() as session:
            job = await session.get(KnowledgeIngestionJob, job_id)
            if (
                job is None
                or job.cancel_requested_at is not None
                or job.stage
                in {
                    IngestionStage.CANCELED,
                    IngestionStage.CANCEL_REQUESTED,
                    IngestionStage.PUBLISHED,
                    IngestionStage.TERMINAL_FAILED,
                    IngestionStage.DUPLICATE,
                    IngestionStage.ACTION_REQUIRED,
                }
                or (generation is not None and job.generation != generation)
            ):
                raise MinerUStageError(KnowledgeErrorCategory.MINERU_PARSE_FAILED)
            return job

    async def _persist_submitted(
        self, job_id: UUID, submissions: dict[str, MinerUSubmission], generation: UUID | None = None
    ) -> None:
        async with self.session_factory.begin() as session:
            job = await self._locked_job(session, job_id, generation)
            job.provider_request_ids_json = {
                "mineru": {key: value.private_checkpoint() for key, value in submissions.items()}
            }
            job.provider_models_json = {"mineru": "official-precision-api-v4"}
            loaded = await load_operation_checkpoint(session, job_id)
            write_operation_checkpoint(
                job, loaded.checkpoint.model_copy(update={"stage": IngestionStage.MINERU_SUBMITTED})
            )
            job.stage = IngestionStage.MINERU_SUBMITTED
            job.progress = max(job.progress, 25)
            job.safe_error_category = None
            job.full_source_url_private = None

    async def _persist_processing(
        self, job_id: UUID, provider_progress: int, generation: UUID | None = None
    ) -> None:
        async with self.session_factory.begin() as session:
            job = await self._locked_job(session, job_id, generation)
            loaded = await load_operation_checkpoint(session, job_id)
            write_operation_checkpoint(
                job,
                loaded.checkpoint.model_copy(update={"stage": IngestionStage.MINERU_PROCESSING}),
            )
            job.stage = IngestionStage.MINERU_PROCESSING
            job.progress = max(job.progress, min(55, 25 + provider_progress // 4))
            job.safe_error_category = None

    async def _persist_saved(
        self,
        job_id: UUID,
        manifest_sha256: str,
        records: tuple[ArtifactRecord, ...],
        generation: UUID | None = None,
    ) -> None:
        async with self.session_factory.begin() as session:
            job = await self._locked_job(session, job_id, generation)
            job.stage = IngestionStage.ARTIFACTS_SAVED
            job.progress = 60
            job.checkpoint_json = {
                **job.checkpoint_json,
                "mineruArtifactManifestSha256": manifest_sha256,
                "mineruArtifacts": [record.as_json() for record in records],
            }
            loaded = await load_operation_checkpoint(session, job_id)
            write_operation_checkpoint(
                job,
                loaded.checkpoint.model_copy(
                    update={
                        "stage": IngestionStage.ARTIFACTS_SAVED,
                        "artifacts": tuple(
                            CheckpointArtifact(
                                relative_path=str(r.relative_path),
                                size_bytes=r.size_bytes,
                                sha256=r.sha256,
                            )
                            for r in records
                        ),
                        "counts": {**loaded.checkpoint.counts, "artifactCount": len(records)},
                    }
                ),
            )
            job.safe_error_category = None

    async def _persist_failure(
        self, job_id: UUID, category: KnowledgeErrorCategory, generation: UUID | None = None
    ) -> None:
        retryable = category in {
            KnowledgeErrorCategory.MINERU_RATE_LIMITED,
            KnowledgeErrorCategory.MINERU_UNAVAILABLE,
        }
        async with self.session_factory.begin() as session:
            job = await self._locked_job(session, job_id, generation)
            if retryable:
                job.checkpoint_json = {
                    **job.checkpoint_json,
                    "resumeStage": str(job.stage),
                }
            stage = IngestionStage.RETRYABLE_FAILED if retryable else IngestionStage.TERMINAL_FAILED
            loaded = await load_operation_checkpoint(session, job_id)
            write_operation_checkpoint(job, loaded.checkpoint.model_copy(update={"stage": stage}))
            job.stage = stage
            job.finished_at = datetime.now(UTC)
            job.safe_error_category = category
            if not retryable:
                job.full_source_url_private = None
                job.terminal_at = datetime.now(UTC)

    @staticmethod
    async def _locked_job(
        session: AsyncSession, job_id: UUID, generation: UUID | None = None
    ) -> KnowledgeIngestionJob:
        job = await session.scalar(
            select(KnowledgeIngestionJob)
            .where(KnowledgeIngestionJob.id == job_id)
            .with_for_update()
        )
        if (
            job is None
            or job.cancel_requested_at is not None
            or job.stage
            in {
                IngestionStage.CANCELED,
                IngestionStage.CANCEL_REQUESTED,
                IngestionStage.PUBLISHED,
                IngestionStage.TERMINAL_FAILED,
                IngestionStage.DUPLICATE,
                IngestionStage.ACTION_REQUIRED,
            }
            or (generation is not None and job.generation != generation)
        ):
            raise MinerUStageError(KnowledgeErrorCategory.MINERU_PARSE_FAILED)
        return job

    @staticmethod
    def _restore_submissions(value: dict[str, object]) -> dict[str, MinerUSubmission]:
        raw = value.get("mineru")
        if not isinstance(raw, dict):
            return {}
        restored: dict[str, MinerUSubmission] = {}
        for key, item in raw.items():
            if not isinstance(key, str) or not isinstance(item, dict):
                continue
            kind = item.get("kind")
            data_id = item.get("dataId")
            batch_id = item.get("batchId")
            task_id = item.get("taskId")
            if kind not in {"batch", "url"} or not isinstance(data_id, str):
                continue
            restored[key] = MinerUSubmission(
                kind,
                data_id,
                batch_id=batch_id if isinstance(batch_id, str) else None,
                task_id=task_id if isinstance(task_id, str) else None,
            )
        return restored

    @staticmethod
    def _data_id(source: SourceSegmentInput | PublicWebPageSource) -> str:
        return (
            source.identity_sha256[:32]
            if isinstance(source, PublicWebPageSource)
            else source.data_id
        )

    @staticmethod
    def _webpage_data_ids(job: KnowledgeIngestionJob) -> frozenset[str]:
        if job.source_url_sha256 is None:
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
        return frozenset((job.source_url_sha256[:32],))

    def _expected_sources(
        self,
        job: KnowledgeIngestionJob,
        sources: tuple[tuple[SourceSegmentInput | PublicWebPageSource, bool], ...],
    ) -> frozenset[str]:
        ids = tuple(self._data_id(source) for source, _ in sources)
        if not sources or len(set(ids)) != len(ids):
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
        if all(
            isinstance(source, SourceSegmentInput) and not webpage for source, webpage in sources
        ):
            count = job.checkpoint_json.get("segmentCount")
            if (
                isinstance(count, bool)
                or not isinstance(count, int)
                or count < 0
                or len(ids) != max(1, count)
            ):
                raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
        elif len(sources) != 1 or not isinstance(sources[0][0], PublicWebPageSource):
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
        return frozenset(ids)

    def _restored_result(
        self, job: KnowledgeIngestionJob, ids: ArtifactIds, *, expected_data_ids: frozenset[str]
    ) -> MinerUStageResult:
        manifest = job.checkpoint_json.get("mineruArtifactManifestSha256")
        raw_records = job.checkpoint_json.get("mineruArtifacts")
        if (
            not isinstance(manifest, str)
            or len(manifest) != 64
            or not isinstance(raw_records, list)
        ):
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
        records: list[ArtifactRecord] = []
        try:
            for value in raw_records:
                if not isinstance(value, dict):
                    raise TypeError
                record = ArtifactRecord(
                    PurePosixPath(str(value["relativePath"])),
                    str(value["mediaType"]),
                    str(value["sourceStage"]),
                    int(value["sizeBytes"]),
                    str(value["sha256"]),
                )
                records.append(record)
            manifest_record = next(
                item
                for item in records
                if item.relative_path == PurePosixPath("manifests/mineru.json")
                and item.sha256 == manifest
            )
            payload_records = tuple(
                r for r in records if r.relative_path != manifest_record.relative_path
            )
            if len({r.relative_path for r in records}) != len(records):
                raise ValueError("duplicate saved parser artifact")
            actual_data_ids = {
                r.relative_path.parts[1]
                for r in payload_records
                if len(r.relative_path.parts) >= 3 and r.relative_path.parts[0] == "mineru"
            }
            if actual_data_ids != expected_data_ids or any(
                not any(
                    r.relative_path == PurePosixPath("mineru") / data_id / "raw-result.zip"
                    for r in payload_records
                )
                for data_id in expected_data_ids
            ):
                raise ValueError("saved parser source inventory mismatch")
            with self.store.open_verified(
                ArtifactReference(
                    ids,
                    manifest_record.relative_path,
                    manifest_record.size_bytes,
                    manifest_record.sha256,
                )
            ) as source:
                if source.read() != ArtifactManifest(payload_records).to_bytes():
                    raise ValueError("saved parser manifest receipt mismatch")
            for record in payload_records:
                with self.store.open_verified(
                    ArtifactReference(ids, record.relative_path, record.size_bytes, record.sha256)
                ):
                    pass
        except (ArtifactStoreError, KeyError, StopIteration, TypeError, ValueError):
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED) from None
        return MinerUStageResult(manifest, tuple(records))
