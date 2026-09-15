from __future__ import annotations

import asyncio
import os
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import BinaryIO, Literal, cast
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from pydantic import SecretStr

from src.modules.knowledge.artifacts.store import _filesystem_path
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.ingestion.sources.url import HttpTransportPort, PublicWebPageSource
from src.modules.knowledge.provider_policy import ARCHIVE_POLICY


class MinerUProviderError(RuntimeError):
    def __init__(
        self,
        category: KnowledgeErrorCategory,
        *,
        retry_after_seconds: int | None = None,
    ) -> None:
        self.category = category
        self.retry_after_seconds = retry_after_seconds
        super().__init__(category.value)


class MinerUState(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCEEDED = "succeeded"


@dataclass(frozen=True, slots=True)
class SourceSegmentInput:
    path: Path
    data_id: str
    model: str = "vlm"


@dataclass(frozen=True, slots=True)
class MinerUSubmission:
    kind: Literal["batch", "url"]
    data_id: str
    batch_id: str | None = None
    task_id: str | None = None

    def private_checkpoint(self) -> dict[str, str]:
        values = {"kind": self.kind, "dataId": self.data_id}
        if self.batch_id is not None:
            values["batchId"] = self.batch_id
        if self.task_id is not None:
            values["taskId"] = self.task_id
        return values


@dataclass(frozen=True, slots=True)
class MinerUStatus:
    state: MinerUState
    progress: int
    artifact_url: SecretStr | None = None
    retry_after_seconds: int | None = None


@dataclass(frozen=True, slots=True)
class MinerUArtifactSet:
    raw_archive: Path


FileSubmitter = Callable[[Path, str, str], str]


class MinerUClient:
    def __init__(
        self,
        token: SecretStr,
        *,
        api: httpx.AsyncClient | None = None,
        file_submitter: FileSubmitter | None = None,
        artifact_transport: HttpTransportPort | None = None,
        artifact_addresses: tuple[str, ...] = (),
        proxy_url: SecretStr | None = None,
    ) -> None:
        self._token = token
        if api is not None and proxy_url is not None:
            raise ValueError("api and proxy_url are mutually exclusive")
        self._api = api or (
            httpx.AsyncClient(
                timeout=30,
                trust_env=False,
                proxy=proxy_url.get_secret_value(),
            )
            if proxy_url is not None
            else httpx.AsyncClient(timeout=30, trust_env=False)
        )
        self._file_submitter = file_submitter or self._sdk_submit
        self._artifact_transport = artifact_transport
        self._artifact_addresses = artifact_addresses

    async def close(self) -> None:
        await self._api.aclose()

    async def submit_file(self, segment: SourceSegmentInput) -> MinerUSubmission:
        try:
            batch_id = await asyncio.to_thread(
                self._file_submitter,
                segment.path,
                segment.model,
                segment.data_id,
            )
        except Exception as error:  # noqa: BLE001 -- vendor errors may contain private data.
            raise MinerUProviderError(self._sdk_error_category(error)) from None
        if not batch_id:
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_PARSE_FAILED)
        return MinerUSubmission("batch", segment.data_id, batch_id=batch_id)

    async def submit_webpage(self, source: PublicWebPageSource) -> MinerUSubmission:
        data_id = uuid4().hex
        response = await self._request(
            "POST",
            "https://mineru.net/api/v4/extract/task",
            json={
                "url": source.canonical_url.get_secret_value(),
                "model_version": "MinerU-HTML",
                "data_id": data_id,
            },
        )
        body = self._body(response)
        data = body.get("data")
        task_id = data.get("task_id") if isinstance(data, dict) else None
        if not isinstance(task_id, str) or not task_id:
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_PARSE_FAILED)
        return MinerUSubmission("url", data_id, task_id=task_id)

    @staticmethod
    def url_submission(task_id: str, data_id: str) -> MinerUSubmission:
        return MinerUSubmission("url", data_id, task_id=task_id)

    async def poll(self, submission: MinerUSubmission) -> MinerUStatus:
        if submission.kind == "url" and submission.task_id:
            response = await self._request(
                "GET",
                f"https://mineru.net/api/v4/extract/task/{submission.task_id}",
            )
            body = self._body(response)
            raw = body.get("data")
            if not isinstance(raw, dict) or raw.get("task_id") != submission.task_id:
                raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
        elif submission.kind == "batch" and submission.batch_id:
            response = await self._request(
                "GET",
                f"https://mineru.net/api/v4/extract-results/batch/{submission.batch_id}",
            )
            body = self._body(response)
            data = body.get("data")
            if not isinstance(data, dict) or data.get("batch_id") != submission.batch_id:
                raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
            rows = data.get("extract_result")
            matches = (
                [
                    row
                    for row in rows
                    if isinstance(row, dict) and row.get("data_id") == submission.data_id
                ]
                if isinstance(rows, list)
                else []
            )
            if not matches:
                return MinerUStatus(MinerUState.PENDING, 0)
            if len(matches) != 1:
                raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
            raw = matches[0]
        else:
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
        if raw.get("data_id") != submission.data_id:
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
        state = str(raw.get("state", "")).lower()
        if state in {"failed", "error"}:
            raise MinerUProviderError(self._provider_failure_category(raw))
        progress = raw.get("progress", 0)
        safe_progress = max(0, min(99, progress if isinstance(progress, int) else 0))
        if state == "done":
            artifact_url = raw.get("full_zip_url")
            if not isinstance(artifact_url, str) or not artifact_url:
                raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
            return MinerUStatus(MinerUState.SUCCEEDED, 100, SecretStr(artifact_url))
        if state in {"running", "converting", "processing"}:
            return MinerUStatus(MinerUState.PROCESSING, safe_progress)
        return MinerUStatus(MinerUState.PENDING, safe_progress)

    async def save_all(self, submission: MinerUSubmission, destination: Path) -> MinerUArtifactSet:
        status = await self.poll(submission)
        if status.state is not MinerUState.SUCCEEDED or status.artifact_url is None:
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_UNAVAILABLE)
        url = status.artifact_url.get_secret_value()
        self._validate_artifact_url(url)
        destination.mkdir(parents=True, exist_ok=True)
        partial = destination / "raw-result.partial"
        archive = destination / "raw-result.zip"
        size = 0
        try:
            if self._artifact_transport is not None:
                pinned_response = await self._artifact_transport.open(
                    SecretStr(url), self._artifact_addresses
                )
                try:
                    if pinned_response.hop.status != 200:
                        raise MinerUProviderError(KnowledgeErrorCategory.MINERU_UNAVAILABLE)
                    with partial.open("xb") as target:
                        async for chunk in pinned_response.iter_bytes():
                            size = self._write_archive_chunk(target, chunk, size)
                        target.flush()
                        os.fsync(target.fileno())
                finally:
                    await pinned_response.close()
            else:
                async with self._api.stream("GET", url, follow_redirects=False) as http_response:
                    self._raise_http(http_response)
                    with partial.open("xb") as target:
                        async for chunk in http_response.aiter_bytes():
                            size = self._write_archive_chunk(target, chunk, size)
                        target.flush()
                        os.fsync(target.fileno())
            with zipfile.ZipFile(partial) as bundle:
                if not bundle.infolist() or bundle.testzip() is not None:
                    raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
            os.replace(partial, archive)
            return MinerUArtifactSet(archive)
        except MinerUProviderError:
            partial.unlink(missing_ok=True)
            archive.unlink(missing_ok=True)
            raise
        except httpx.HTTPError:
            partial.unlink(missing_ok=True)
            archive.unlink(missing_ok=True)
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_UNAVAILABLE) from None
        except (OSError, zipfile.BadZipFile):
            partial.unlink(missing_ok=True)
            archive.unlink(missing_ok=True)
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID) from None

    @staticmethod
    def _write_archive_chunk(target: BinaryIO, chunk: bytes, size: int) -> int:
        next_size = size + len(chunk)
        if next_size > ARCHIVE_POLICY.max_single_entry_bytes:
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
        target.write(chunk)
        return next_size

    async def _request(
        self,
        method: str,
        url: str,
        *,
        json: object | None = None,
    ) -> httpx.Response:
        try:
            response = await self._api.request(
                method,
                url,
                headers={"Authorization": "Bearer " + self._token.get_secret_value()},
                json=json,
            )
        except httpx.HTTPError:
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_UNAVAILABLE) from None
        self._raise_http(response)
        return response

    @staticmethod
    def _raise_http(response: httpx.Response) -> None:
        if response.status_code < 400:
            return
        retry_after = response.headers.get("retry-after")
        retry_seconds = int(retry_after) if retry_after and retry_after.isdigit() else None
        if response.status_code in {401, 403}:
            category = KnowledgeErrorCategory.MINERU_AUTH_FAILED
        elif response.status_code == 429:
            category = KnowledgeErrorCategory.MINERU_RATE_LIMITED
        else:
            category = KnowledgeErrorCategory.MINERU_UNAVAILABLE
        raise MinerUProviderError(category, retry_after_seconds=retry_seconds)

    @staticmethod
    def _body(response: httpx.Response) -> dict[str, object]:
        try:
            body = response.json()
        except ValueError:
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID) from None
        if not isinstance(body, dict):
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
        code = str(body.get("code"))
        if code not in {"0", "0.0"}:
            if code in {"A0202", "A0211"}:
                category = KnowledgeErrorCategory.MINERU_AUTH_FAILED
            elif code in {"-60018", "-60019"}:
                category = KnowledgeErrorCategory.MINERU_RATE_LIMITED
            else:
                category = KnowledgeErrorCategory.MINERU_PARSE_FAILED
            raise MinerUProviderError(category)
        return body

    @staticmethod
    def _provider_failure_category(raw: dict[str, object]) -> KnowledgeErrorCategory:
        message = str(raw.get("err_msg", "")).casefold()
        if "auth" in message or "token" in message:
            return KnowledgeErrorCategory.MINERU_AUTH_FAILED
        if "rate" in message or "limit" in message:
            return KnowledgeErrorCategory.MINERU_RATE_LIMITED
        return KnowledgeErrorCategory.MINERU_PARSE_FAILED

    @staticmethod
    def _sdk_error_category(error: Exception) -> KnowledgeErrorCategory:
        name = type(error).__name__
        if name in {"AuthError", "NoAuthClientError"}:
            return KnowledgeErrorCategory.MINERU_AUTH_FAILED
        if name == "QuotaExceededError":
            return KnowledgeErrorCategory.MINERU_RATE_LIMITED
        if name in {
            "ExtractFailedError",
            "FileTooLargeError",
            "FlashFileTooLargeError",
            "FlashPageLimitError",
            "FlashParamError",
            "FlashUnsupportedTypeError",
            "PageLimitError",
            "ParamError",
        }:
            return KnowledgeErrorCategory.MINERU_PARSE_FAILED
        return KnowledgeErrorCategory.MINERU_UNAVAILABLE

    @staticmethod
    def _validate_artifact_url(url: str) -> None:
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname != "cdn-mineru.openxlab.org.cn"
            or parsed.port not in {None, 443}
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)

    def _sdk_submit(self, path: Path, model: str, data_id: str) -> str:
        from mineru import FileParam, MinerU  # type: ignore[import-untyped]

        rendered = str(_filesystem_path(path))
        with MinerU(self._token.get_secret_value()) as sdk:
            return cast(
                str,
                sdk.submit(
                    rendered,
                    model=model,
                    file_params={rendered: FileParam(data_id=data_id)},
                ),
            )
