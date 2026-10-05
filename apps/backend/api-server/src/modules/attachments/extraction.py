"""Official MarkItDown conversion; called only inside the bounded conversion worker."""

from __future__ import annotations

import asyncio
import hashlib
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from pathlib import Path, PurePath
from typing import BinaryIO
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from src.modules.attachments.exceptions import (
    AttachmentConflict,
    AttachmentNotFound,
    ExtractionFailed,
)
from src.modules.attachments.models import ChatAttachmentExtraction
from src.modules.attachments.schemas import AttachmentScope, ExtractionView
from src.modules.attachments.service import AttachmentService, extraction_view
from src.modules.common.exceptions import ApiError

CONVERSION_IMAGE = "attachments-markitdown:0.1.8"
MAX_OUTPUT_BYTES = 4 * 1024 * 1024
MAX_INPUT_BYTES = 50 * 1024 * 1024

_TEXT_EXTENSIONS = {
    ".txt",
    ".md",
    ".csv",
    ".json",
    ".xml",
    ".yaml",
    ".yml",
    ".log",
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".css",
    ".sql",
}
_DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".pptx", ".xlsx", ".xls", ".html", ".htm", ".epub"}


class ExtractionService:
    """PostgreSQL owns jobs; the lifespan's bounded workers only execute claimed rows."""

    def __init__(
        self,
        attachments: AttachmentService,
        *,
        concurrency: int = 1,
        timeout_seconds: float = 60,
        profile: str = "offline-text-v1",
    ):
        self.attachments = attachments
        self.sessions = attachments.sessions
        self.concurrency = concurrency
        self.timeout_seconds = timeout_seconds
        self.profile = profile
        self.converter_version = version("markitdown")
        self._wake = asyncio.Event()
        self._stopped = False
        self._tasks: list[asyncio.Task[None]] = []

    @staticmethod
    def _view(row: ChatAttachmentExtraction) -> ExtractionView:
        return extraction_view(row)

    async def ensure(self, scope: AttachmentScope, attachment_id: UUID) -> ExtractionView:
        original = await self.attachments.get(attachment_id, scope)
        if original.status != "referenced" or original.sha256 is None:
            raise AttachmentConflict()
        supported = (
            PurePath(original.filename).suffix.lower() in _TEXT_EXTENSIONS | _DOCUMENT_EXTENSIONS
        )
        async with self.sessions.begin() as session:
            await session.execute(
                insert(ChatAttachmentExtraction)
                .values(
                    id=uuid4(),
                    attachment_id=attachment_id,
                    source_sha256=original.sha256,
                    converter_version=self.converter_version,
                    profile=self.profile,
                    status="pending" if supported else "unsupported",
                    attempt=0,
                )
                .on_conflict_do_nothing(constraint="chat_attachment_extraction_cache_key")
            )
            row = await session.scalar(
                select(ChatAttachmentExtraction).where(
                    ChatAttachmentExtraction.attachment_id == attachment_id,
                    ChatAttachmentExtraction.source_sha256 == original.sha256,
                    ChatAttachmentExtraction.converter_version == self.converter_version,
                    ChatAttachmentExtraction.profile == self.profile,
                )
            )
            assert row is not None
            result = self._view(row)
        self._wake.set()
        return result

    async def get(self, scope: AttachmentScope, extraction_id: UUID) -> ExtractionView:
        async with self.sessions() as session:
            row = await session.get(ChatAttachmentExtraction, extraction_id)
            if row is None:
                raise AttachmentNotFound()
            await self.attachments.get(row.attachment_id, scope)
            return self._view(row)

    async def open_content(self, scope: AttachmentScope, extraction_id: UUID) -> BinaryIO:
        async with self.sessions() as session:
            row = await session.get(ChatAttachmentExtraction, extraction_id)
            if row is None:
                raise AttachmentNotFound()
            await self.attachments.get(row.attachment_id, scope)
            if row.status != "ready" or not row.object_key or not row.sha256:
                raise AttachmentConflict()
            return await asyncio.to_thread(
                self.attachments.store.open_verified, row.object_key, sha256=row.sha256
            )

    async def recover_pending(self) -> int:
        async with self.sessions.begin() as session:
            rows = list(
                await session.scalars(
                    select(ChatAttachmentExtraction)
                    .where(
                        ChatAttachmentExtraction.status == "running",
                        ChatAttachmentExtraction.lease_until < datetime.now(UTC),
                    )
                    .with_for_update(skip_locked=True)
                )
            )
            for row in rows:
                row.status = "pending" if row.attempt < 3 else "failed"
                row.error_category = None if row.attempt < 3 else "EXTRACTION_RECOVERY_EXHAUSTED"
                row.lease_until = None
        self._wake.set()
        return len(rows)

    async def start(self) -> None:
        await self.recover_pending()
        self._tasks = [
            asyncio.create_task(self._loop(), name="attachment-extraction")
            for _ in range(self.concurrency)
        ]

    async def stop(self) -> None:
        self._stopped = True
        self._wake.set()
        # Finish bounded subprocess cleanup before shutdown; never detach a worker thread.
        await asyncio.gather(*self._tasks)

    async def _loop(self) -> None:
        while not self._stopped:
            try:
                worked = await self._process_one()
            except SQLAlchemyError:
                # Durable leases allow retry after a transient database outage.
                worked = False
            if worked:
                continue
            self._wake.clear()
            try:
                await asyncio.wait_for(self._wake.wait(), timeout=5)
            except TimeoutError:
                try:
                    await self.recover_pending()
                    await self.attachments.cleanup_unsealed(datetime.now(UTC))
                except SQLAlchemyError:
                    pass

    async def _process_one(self) -> bool:
        async with self.sessions.begin() as session:
            row = await session.scalar(
                select(ChatAttachmentExtraction)
                .where(
                    ChatAttachmentExtraction.status == "pending",
                    ChatAttachmentExtraction.profile == self.profile,
                    ChatAttachmentExtraction.converter_version == self.converter_version,
                )
                .order_by(ChatAttachmentExtraction.created_at)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if row is None:
                return False
            row.status = "running"
            row.attempt += 1
            row.lease_until = datetime.now(UTC) + timedelta(seconds=self.timeout_seconds + 30)
            extraction_id, attachment_id, attempt = row.id, row.attachment_id, row.attempt
        try:
            original, source = await self.attachments.open_content(attachment_id)
            with source, tempfile.TemporaryDirectory(prefix="attachment-extraction-") as directory:
                output = Path(directory) / "content.md"
                # The path belongs to the verified private store, never caller input.
                await asyncio.to_thread(
                    run_extraction_process,
                    Path(source.name),
                    output,
                    filename=original.filename,
                    mime_type=original.mime_type,
                    timeout_seconds=self.timeout_seconds,
                )
                with output.open("rb") as converted:
                    digest = hashlib.file_digest(converted, "sha256").hexdigest()
                    converted.seek(0)
                    size = output.stat().st_size
                    if size > MAX_OUTPUT_BYTES:
                        raise ExtractionFailed()
                    async with self.sessions.begin() as session:
                        current = await session.get(
                            ChatAttachmentExtraction, extraction_id, with_for_update=True
                        )
                        if (
                            current is None
                            or current.status != "running"
                            or current.attempt != attempt
                        ):
                            return True
                        # Verify original again before associating derived text with its hash.
                        _, verified = await self.attachments.open_content(attachment_id)
                        verified.close()
                        if size:
                            try:
                                stored = await asyncio.to_thread(
                                    self.attachments.store.put_derived,
                                    attachment_id,
                                    extraction_id,
                                    converted,
                                    max_bytes=MAX_OUTPUT_BYTES,
                                )
                                current.object_key = stored.object_key
                            except FileExistsError:
                                key = f"{attachment_id.hex}/{extraction_id.hex}.md"
                                with self.attachments.store.open_verified(key, sha256=digest):
                                    current.object_key = key
                            current.sha256, current.size_bytes = digest, size
                        current.status = "ready" if size else "empty"
                        current.lease_until = None
        except (ApiError, OSError, ValueError) as error:
            async with self.sessions.begin() as session:
                current = await session.get(
                    ChatAttachmentExtraction, extraction_id, with_for_update=True
                )
                if (
                    current is not None
                    and current.status == "running"
                    and current.attempt == attempt
                ):
                    current.status = "failed"
                    current.error_category = (
                        error.category if isinstance(error, ApiError) else "EXTRACTION_FAILED"
                    )
                    current.lease_until = None
        return True


def run_extraction_process(
    input_path: Path, output_path: Path, *, filename: str, mime_type: str, timeout_seconds: float
) -> None:
    """Run a fixed local container; no Docker socket, host mount, or credentials inside it."""
    import os
    import subprocess
    import threading
    from uuid import uuid4

    from src.modules.attachments.exceptions import ExtractionTimeout

    name = f"attachment-extraction-{uuid4().hex}"
    endpoint = (
        "npipe:////./pipe/dockerDesktopLinuxEngine"
        if os.name == "nt"
        else "unix:///var/run/docker.sock"
    )
    docker = ["docker", "--host", endpoint]
    command = [
        *docker,
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "--network=none",
        "--memory=1g",
        "--memory-swap=1g",
        "--cpus=1",
        "--pids-limit=64",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--log-driver=none",
        "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
        "--ulimit=fsize=8388608:8388608",
        "--user=65534:65534",
        "--entrypoint=/usr/bin/timeout",
        "-i",
        CONVERSION_IMAGE,
        "--signal=KILL",
        f"{max(timeout_seconds, 0.001)}s",
        "python",
        "-m",
        "src.modules.attachments.extraction",
        "--worker",
        filename,
        mime_type,
    ]
    environment = {
        key: value
        for key in ("PATH", "SystemRoot", "WINDIR", "TEMP", "TMP")
        if (value := os.environ.get(key)) is not None
    }
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    timed_out = threading.Event()
    try:
        with (
            input_path.open("rb") as source,
            subprocess.Popen(
                command,
                stdin=source,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=environment,
                shell=False,
                creationflags=flags,
            ) as child,
        ):

            def expire() -> None:
                timed_out.set()
                child.kill()

            timer = threading.Timer(timeout_seconds, expire)
            timer.start()
            try:
                assert child.stdout is not None
                result = child.stdout.read(MAX_OUTPUT_BYTES + 1)
                if len(result) > MAX_OUTPUT_BYTES:
                    child.kill()
                    raise ExtractionFailed()
                child.wait()
                if timed_out.is_set():
                    raise ExtractionTimeout()
                if child.returncode != 0:
                    raise ExtractionFailed()
                result.decode("utf-8", errors="strict")
                with output_path.open("xb") as output:
                    output.write(result)
                    output.flush()
                    os.fsync(output.fileno())
            finally:
                timer.cancel()
                if child.poll() is None:
                    child.kill()
                child.wait()
    except (OSError, UnicodeError):
        raise ExtractionFailed() from None
    finally:
        # Killing the Docker client alone does not terminate its container.
        # The unique name belongs exclusively to this conversion invocation.
        try:
            cleanup = subprocess.run(
                [*docker, "rm", "--force", name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=environment,
                shell=False,
                timeout=15,
                creationflags=flags,
                check=False,
            )
            if cleanup.returncode != 0:
                # --rm may already have removed it. Prove absence rather than
                # interpreting every Docker error as successful cleanup.
                remaining = subprocess.run(
                    [*docker, "ps", "-aq", "--filter", f"name=^/{name}$"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    env=environment,
                    shell=False,
                    timeout=15,
                    creationflags=flags,
                    check=False,
                )
                if remaining.returncode != 0 or remaining.stdout.strip():
                    raise ExtractionFailed()
        except (OSError, subprocess.TimeoutExpired):
            raise ExtractionFailed() from None


def extract_document(source: BinaryIO, *, filename: str, mime_type: str) -> str:
    from markitdown import DocumentConverter, MarkItDown, MarkItDownException, StreamInfo
    from markitdown.converters import (
        DocxConverter,
        EpubConverter,
        HtmlConverter,
        PdfConverter,
        PptxConverter,
        XlsConverter,
        XlsxConverter,
    )

    extension = PurePath(filename).suffix.lower()
    if extension in {
        ".txt",
        ".md",
        ".csv",
        ".json",
        ".xml",
        ".yaml",
        ".yml",
        ".log",
        ".py",
        ".ts",
        ".tsx",
        ".js",
        ".css",
        ".sql",
    }:
        try:
            return source.read().decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ExtractionFailed() from None
    # Narrow the official registry: a corrupt Office file must not fall through
    # to generic ZIP recursion, audio, web retrieval, or image description.
    converters: dict[str, Callable[[], DocumentConverter]] = {
        ".pdf": PdfConverter,
        ".docx": DocxConverter,
        ".pptx": PptxConverter,
        ".xlsx": XlsxConverter,
        ".xls": XlsConverter,
        ".html": HtmlConverter,
        ".htm": HtmlConverter,
        ".epub": EpubConverter,
    }
    converter = converters.get(extension)
    if converter is None:
        raise ExtractionFailed()
    try:
        engine = MarkItDown(enable_builtins=False, enable_plugins=False)
        engine.register_converter(converter())
        result = engine.convert_stream(
            source,
            stream_info=StreamInfo(
                filename=filename,
                extension=extension,
                mimetype=mime_type,
            ),
        )
        return str(result.markdown)
    except (MarkItDownException, OSError, ValueError):
        # Vendor errors can contain document text and local paths.
        raise ExtractionFailed() from None


def _worker() -> int:
    import io
    import sys
    import zipfile

    if len(sys.argv) != 4 or sys.argv[1] != "--worker":
        return 2
    raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        return 3
    stream = io.BytesIO(raw)
    # Inspect ZIP directory budgets without extracting or interpreting documents.
    if zipfile.is_zipfile(stream):
        with zipfile.ZipFile(stream) as archive:
            entries = archive.infolist()
            if len(entries) > 10000 or sum(item.file_size for item in entries) > 128 * 1024 * 1024:
                return 3
    stream.seek(0)
    try:
        result = extract_document(stream, filename=sys.argv[2], mime_type=sys.argv[3]).encode(
            "utf-8"
        )
        if len(result) > MAX_OUTPUT_BYTES:
            return 3
        sys.stdout.buffer.write(result)
        return 0
    except (ExtractionFailed, OSError, ValueError):
        return 4


if __name__ == "__main__":
    raise SystemExit(_worker())
