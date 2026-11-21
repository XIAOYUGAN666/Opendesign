from __future__ import annotations

import asyncio
import json
import shutil
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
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
from src.modules.knowledge.enums import IngestionStage, KnowledgeErrorCategory
from src.modules.knowledge.ingestion.checkpoints import (
    CheckpointArtifact,
    load_operation_checkpoint,
    write_operation_checkpoint,
)
from src.modules.knowledge.integrations.mineru import (
    MinerUProviderError,
    MinerUState,
    MinerUStatus,
    MinerUSubmission,
    SourceSegmentInput,
)
from src.modules.knowledge.models import KnowledgeIngestionJob
from src.modules.knowledge.provider_policy import ARCHIVE_POLICY, MINERU_POLICY
from src.modules.knowledge.representation.html import read_mineru_html_blocks
from src.modules.knowledge.representation.mineru import decode_content_list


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
        max_polls: int | None = None,
        poll_interval_seconds: float = 2.0,
        deadline_seconds: float = 600.0,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if (
            (max_polls is not None and max_polls < 1)
            or poll_interval_seconds < 0
            or deadline_seconds <= 0
        ):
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
        return await self._run(job_id, ids, segments, generation=generation)

    async def resume(
        self,
        job_id: UUID,
        ids: ArtifactIds,
        *,
        segments: tuple[SourceSegmentInput, ...] | None = None,
        generation: UUID | None = None,
    ) -> MinerUStageResult:
        # A partial submission journal cannot replace the verified source manifest.
        if segments is None:
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
        return await self._run(job_id, ids, segments, generation=generation)

    async def _run(
        self,
        job_id: UUID,
        ids: ArtifactIds,
        sources: tuple[SourceSegmentInput, ...],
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
            return await asyncio.to_thread(
                self._restored_result, job, ids, expected_data_ids=expected_data_ids
            )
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
            stored_routes = job.provider_models_json.get("mineru_segment_routes", {})
            routes = {
                source.data_id: stored_routes.get(source.data_id, source.model)
                if isinstance(stored_routes, dict)
                else source.model
                for source in sources
            }
            await self._submit_pending(
                job,
                tuple(source for source in sources if source.data_id not in submissions),
                submissions,
            )
            saved = await asyncio.to_thread(self._restore_segments, job, ids, submissions)
            pending = tuple(source for source in sources if source.data_id not in saved)
            while pending:
                groups: dict[str, list[MinerUSubmission]] = defaultdict(list)
                for source in pending:
                    submission = submissions[source.data_id]
                    groups[submission.batch_id].append(submission)
                outcomes = {}
                for batch in groups.values():
                    outcomes.update(await self._wait_batch(job, tuple(batch)))
                fallback = []
                failure = None
                for source in pending:
                    data_id = source.data_id
                    outcome = outcomes[data_id]
                    if isinstance(outcome, MinerUStatus):
                        await self._load(job_id, job.generation)
                        submission = submissions[data_id]
                        records = await self._save_segment(
                            job_id, ids, submission, source.model == "html", status=outcome
                        )
                        await self._persist_segment(job, submission, records)
                        saved[data_id] = records
                    elif (
                        outcome.resubmit
                        and routes[data_id] == "vlm"
                        and source.path.suffix.lower() == ".pdf"
                    ):
                        routes[data_id] = "pipeline"
                        fallback.append(replace(source, model="pipeline"))
                    else:
                        failure = outcome if failure is None else failure
                if failure is not None:
                    raise failure
                pending = tuple(fallback)
                await self._submit_pending(job, pending, submissions)
            for source in sources:
                all_records.extend(saved[source.data_id])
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

    async def _submit_pending(
        self,
        job: KnowledgeIngestionJob,
        sources: tuple[SourceSegmentInput, ...],
        submissions: dict[str, MinerUSubmission],
    ) -> None:
        by_model: dict[str, list[SourceSegmentInput]] = defaultdict(list)
        for source in sources:
            by_model[source.model].append(source)
        for model, items in by_model.items():
            cap = MINERU_POLICY.max_batch_files
            for offset in range(0, len(items), cap):
                await self._load(job.id, job.generation)
                group = tuple(items[offset : offset + cap])
                accepted = (
                    (await self.mineru.submit_file(group[0]),)
                    if len(group) == 1
                    else await self.mineru.submit_files(group)
                )
                data_ids = tuple(source.data_id for source in group)
                if (
                    tuple(item.data_id for item in accepted) != data_ids
                    or len({item.batch_id for item in accepted}) != 1
                ):
                    raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
                submissions.update((item.data_id, item) for item in accepted)
                await self._persist_submitted(
                    job.id, submissions, job.generation, model=model, data_ids=data_ids
                )

    async def _wait_batch(
        self, job: KnowledgeIngestionJob, submissions: tuple[MinerUSubmission, ...]
    ) -> dict[str, MinerUStatus | MinerUProviderError]:
        outcomes: dict[str, MinerUStatus | MinerUProviderError] = {}
        last_progress: dict[str, tuple[MinerUState, int, float]] = {}
        deadline = self.clock() + self.deadline_seconds
        polls = 0
        while self.clock() < deadline and (self.max_polls is None or polls < self.max_polls):
            polls += 1
            await self._load(job.id, job.generation)
            pending = tuple(item for item in submissions if item.data_id not in outcomes)
            result: dict[str, MinerUStatus | MinerUProviderError]
            if len(pending) == 1:
                item = pending[0]
                try:
                    result = {item.data_id: await self.mineru.poll(item)}
                except MinerUProviderError as error:
                    result = {item.data_id: error}
            else:
                result = await self.mineru.poll_batch(pending)
            if set(result) != {item.data_id for item in pending}:
                raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
            for data_id, status in result.items():
                if isinstance(status, MinerUProviderError) or status.state is MinerUState.SUCCEEDED:
                    outcomes[data_id] = status
                else:
                    previous = last_progress.get(data_id)
                    if previous is None or previous[:2] != (status.state, status.progress):
                        last_progress[data_id] = (status.state, status.progress, self.clock())
            if len(outcomes) == len(submissions):
                return outcomes
            progress = sum(
                status.progress if isinstance(status, MinerUStatus) else 0
                for status in result.values()
            ) // len(result)
            await self._persist_processing(job.id, progress, job.generation)
            if self.poll_interval_seconds:
                jitter = self._jitter.uniform(0, min(1.0, self.poll_interval_seconds * 0.25))
                await self.sleeper(self.poll_interval_seconds + jitter)
        for item in submissions:
            if item.data_id not in outcomes:
                last = last_progress.get(item.data_id)
                # A queue wait should keep its provider receipt. Only a batch
                # with no parsing progress for a sustained period may reroute.
                stalled = (
                    last is not None
                    and last[0] is MinerUState.PROCESSING
                    and self.clock() - last[2] >= 90
                )
                outcomes[item.data_id] = MinerUProviderError(
                    KnowledgeErrorCategory.MINERU_UNAVAILABLE, resubmit=stalled
                )
        return outcomes

    async def _save_segment(
        self,
        job_id: UUID,
        ids: ArtifactIds,
        submission: MinerUSubmission,
        is_webpage: bool,
        *,
        status: MinerUStatus,
    ) -> tuple[ArtifactRecord, ...]:
        work = self.store.root / "staging" / str(job_id) / f"mineru-{uuid4().hex}"
        artifact_set = await self.mineru.save_all(submission, work / "download", status=status)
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
        if is_webpage:
            html_records = tuple(
                record for record in records if record.relative_path.name.casefold() == "main.html"
            )
            valid = len(html_records) == 1
            if valid:
                member = _filesystem_path(extracted.joinpath(*html_records[0].relative_path.parts))
                try:
                    valid = bool(read_mineru_html_blocks(member.read_bytes()))
                except (OSError, ValueError) as error:
                    raise ArchiveExtractionError("MinerU main HTML is invalid") from error
        else:
            content_records = tuple(
                record
                for record in records
                if record.relative_path.name.casefold().endswith("_content_list.json")
                or record.relative_path.name.casefold() == "content_list.json"
            )
            valid = len(content_records) == 1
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
            blocks, _ = decode_content_list(payload, content_path.name)
        except (OSError, TypeError, ValueError) as error:
            raise ArchiveExtractionError("MinerU content list is invalid") from error
        for block in blocks:
            paths = [block.get(key) for key in ("img_path", "image_path", "asset_path")]
            structured = block.get("content")
            if isinstance(structured, dict):
                image_source = structured.get("image_source")
                if isinstance(image_source, dict):
                    paths.append(image_source.get("path"))
            for reference in paths:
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
        self,
        job_id: UUID,
        submissions: dict[str, MinerUSubmission],
        generation: UUID,
        *,
        model: str,
        data_ids: tuple[str, ...],
    ) -> None:
        async with self.session_factory.begin() as session:
            job = await self._locked_job(session, job_id, generation)
            job.provider_request_ids_json = {
                "mineru": {key: value.private_checkpoint() for key, value in submissions.items()}
            }
            route = "MinerU-HTML" if model == "html" else model
            routes = dict(job.provider_models_json.get("mineru_segment_routes", {}))
            routes.update(dict.fromkeys(data_ids, model))
            job.provider_models_json = {
                "mineru": "official-precision-api-v4",
                "mineru_route": route if len(set(routes.values())) <= 1 else "mixed",
                "mineru_segment_routes": routes,
            }
            loaded = await load_operation_checkpoint(session, job_id)
            write_operation_checkpoint(
                job, loaded.checkpoint.model_copy(update={"stage": IngestionStage.MINERU_SUBMITTED})
            )
            job.stage = IngestionStage.MINERU_SUBMITTED
            job.progress = max(job.progress, 25)
            job.safe_error_category = None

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
                **{k: v for k, v in job.checkpoint_json.items() if k != "mineruSavedSegments"},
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

    async def _persist_segment(
        self,
        job: KnowledgeIngestionJob,
        submission: MinerUSubmission,
        records: tuple[ArtifactRecord, ...],
    ) -> None:
        async with self.session_factory.begin() as session:
            current = await self._locked_job(session, job.id, job.generation)
            saved = current.checkpoint_json.get("mineruSavedSegments", {})
            current.checkpoint_json = {
                **current.checkpoint_json,
                "mineruSavedSegments": {
                    **saved,
                    submission.data_id: {
                        "batchId": submission.batch_id,
                        "records": [record.as_json() for record in records],
                    },
                },
            }

    def _restore_segments(
        self,
        job: KnowledgeIngestionJob,
        ids: ArtifactIds,
        submissions: dict[str, MinerUSubmission],
    ) -> dict[str, tuple[ArtifactRecord, ...]]:
        restored = {}
        try:
            saved = job.checkpoint_json.get("mineruSavedSegments", {})
            if not isinstance(saved, dict):
                raise TypeError("invalid saved parser segment")
            for data_id, value in saved.items():
                if (
                    not isinstance(value, dict)
                    or value.get("batchId") != submissions[data_id].batch_id
                ):
                    raise ValueError("saved parser segment batch changed")
                records = self._records_from_json(value["records"])
                prefix = PurePosixPath("mineru") / data_id
                paths = {record.relative_path for record in records}
                if (
                    len(paths) != len(records)
                    or prefix / "raw-result.zip" not in paths
                    or len(paths) < 2
                    or any(not path.is_relative_to(prefix) for path in paths)
                ):
                    raise ValueError("saved parser segment scope changed")
                for record in records:
                    with self.store.open_verified(self.store.reference(ids, record)):
                        pass
                restored[data_id] = records
        except (ArtifactStoreError, ArtifactPathError, KeyError, TypeError, ValueError):
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED) from None
        return restored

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
            data_id = item.get("dataId")
            batch_id = item.get("batchId")
            if (
                set(item) != {"kind", "dataId", "batchId"}
                or item.get("kind") != "batch"
                or not isinstance(data_id, str)
                or not isinstance(batch_id, str)
                or not batch_id
            ):
                continue
            restored[key] = MinerUSubmission(data_id, batch_id)
        return restored

    def _expected_sources(
        self,
        job: KnowledgeIngestionJob,
        sources: tuple[SourceSegmentInput, ...],
    ) -> frozenset[str]:
        ids = frozenset(source.data_id for source in sources)
        count = job.checkpoint_json.get("segmentCount")
        if (
            len(ids) != len(sources)
            or isinstance(count, bool)
            or not isinstance(count, int)
            or count < 0
            or len(ids) != max(1, count)
        ):
            raise MinerUStageError(KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED)
        return ids

    @staticmethod
    def _records_from_json(raw_records: object) -> tuple[ArtifactRecord, ...]:
        if not isinstance(raw_records, list):
            raise TypeError
        records = []
        for value in raw_records:
            if not isinstance(value, dict):
                raise TypeError
            records.append(
                ArtifactRecord(
                    PurePosixPath(str(value["relativePath"])),
                    str(value["mediaType"]),
                    str(value["sourceStage"]),
                    int(value["sizeBytes"]),
                    str(value["sha256"]),
                )
            )
        return tuple(records)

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
        try:
            records = self._records_from_json(raw_records)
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
