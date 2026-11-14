from __future__ import annotations

import asyncio
import os
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import BinaryIO, cast
from urllib.parse import urlsplit

import aiohttp
import httpx
from pydantic import SecretStr

from src.modules.knowledge.artifacts.store import _filesystem_path
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.ingestion.sources.url import HttpTransportPort
from src.modules.knowledge.provider_policy import ARCHIVE_POLICY, MINERU_POLICY


class MinerUProviderError(RuntimeError):
    def __init__(
        self,
        category: KnowledgeErrorCategory,
        *,
        retry_after_seconds: int | None = None,
        resubmit: bool = False,
    ) -> None:
        self.category = category
        self.retry_after_seconds = retry_after_seconds
        self.resubmit = resubmit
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
    data_id: str
    batch_id: str

    def private_checkpoint(self) -> dict[str, str]:
        return {"kind": "batch", "dataId": self.data_id, "batchId": self.batch_id}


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
        batch_submitter: Callable[[tuple[SourceSegmentInput, ...]], str] | None = None,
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
        self._file_submitter = file_submitter
        self._batch_submitter = batch_submitter or self._sdk_submit_files
        self._artifact_transport = artifact_transport
        self._artifact_addresses = artifact_addresses
        self._batch_polls: dict[str, asyncio.Task[httpx.Response]] = {}

    async def close(self) -> None:
        if self._batch_polls:
            await asyncio.gather(*self._batch_polls.values(), return_exceptions=True)
        await self._api.aclose()

    async def submit_file(self, segment: SourceSegmentInput) -> MinerUSubmission:
        return (await self.submit_files((segment,)))[0]

    async def submit_files(
        self, segments: tuple[SourceSegmentInput, ...]
    ) -> tuple[MinerUSubmission, ...]:
        if (
            not 1 <= len(segments) <= MINERU_POLICY.max_batch_files
            or len({item.model for item in segments}) != 1
            or len({item.data_id for item in segments}) != len(segments)
            or len({item.path for item in segments}) != len(segments)
        ):
            raise ValueError("invalid MinerU submission group")
        try:
            if len(segments) == 1 and self._file_submitter is not None:
                segment = segments[0]
                batch_id = await asyncio.to_thread(
                    self._file_submitter, segment.path, segment.model, segment.data_id
                )
            else:
                batch_id = await asyncio.to_thread(self._batch_submitter, segments)
        except Exception as error:  # noqa: BLE001 -- vendor errors may contain private data.
            raise MinerUProviderError(self._sdk_error_category(error)) from None
        if not batch_id:
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_PARSE_FAILED)
        return tuple(MinerUSubmission(segment.data_id, batch_id) for segment in segments)

    async def poll(self, submission: MinerUSubmission) -> MinerUStatus:
        result = (await self.poll_batch((submission,)))[submission.data_id]
        if isinstance(result, MinerUProviderError):
            raise result
        return result

    async def poll_batch(
        self, submissions: tuple[MinerUSubmission, ...]
    ) -> dict[str, MinerUStatus | MinerUProviderError]:
        batch_ids = {item.batch_id for item in submissions}
        requested = {item.data_id for item in submissions}
        if len(batch_ids) != 1 or len(requested) != len(submissions):
            raise ValueError("invalid MinerU poll group")
        batch_id = next(iter(batch_ids))
        response = await self._batch_response(batch_id)
        data = self._body(response).get("data")
        if not isinstance(data, dict) or data.get("batch_id") != batch_id:
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
        rows = data.get("extract_result")
        if not isinstance(rows, list):
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
        results: dict[str, MinerUStatus | MinerUProviderError] = {}
        for row in rows:
            data_id = row.get("data_id") if isinstance(row, dict) else None
            if not isinstance(data_id, str) or data_id not in requested:
                continue
            if data_id in results:
                results[data_id] = MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
                continue
            try:
                results[data_id] = self._status(row)
            except MinerUProviderError as error:
                results[data_id] = error
        return {key: results.get(key, MinerUStatus(MinerUState.PENDING, 0)) for key in requested}

    async def _batch_response(self, batch_id: str) -> httpx.Response:
        task = self._batch_polls.get(batch_id)
        if task is None:
            task = asyncio.create_task(
                self._request("GET", f"https://mineru.net/api/v4/extract-results/batch/{batch_id}")
            )
            self._batch_polls[batch_id] = task

            def release(completed: asyncio.Task[httpx.Response]) -> None:
                self._batch_polls.pop(batch_id, None)
                if not completed.cancelled():
                    completed.exception()

            task.add_done_callback(release)
        return await asyncio.shield(task)

    def _status(self, raw: dict[str, object]) -> MinerUStatus:
        state = str(raw.get("state", "")).lower()
        if state in {"failed", "error"}:
            if (
                str(raw.get("err_msg", "")).strip().casefold()
                == "parsing failed, please try again later"
            ):
                raise MinerUProviderError(KnowledgeErrorCategory.MINERU_UNAVAILABLE, resubmit=True)
            raise MinerUProviderError(self._provider_failure_category(raw))
        progress = raw.get("progress", 0)
        page_progress = raw.get("extract_progress")
        if isinstance(page_progress, dict):
            extracted = page_progress.get("extracted_pages")
            total = page_progress.get("total_pages")
            if type(extracted) is int and type(total) is int and total > 0:
                progress = extracted * 100 // total
        safe_progress = max(0, min(99, progress if isinstance(progress, int) else 0))
        if state == "done":
            artifact_url = raw.get("full_zip_url")
            if not isinstance(artifact_url, str) or not artifact_url:
                raise MinerUProviderError(KnowledgeErrorCategory.MINERU_OUTPUT_INVALID)
            return MinerUStatus(MinerUState.SUCCEEDED, 100, SecretStr(artifact_url))
        if state in {"running", "converting", "processing"}:
            return MinerUStatus(MinerUState.PROCESSING, safe_progress)
        return MinerUStatus(MinerUState.PENDING, safe_progress)

    async def save_all(
        self, submission: MinerUSubmission, destination: Path, *, status: MinerUStatus | None = None
    ) -> MinerUArtifactSet:
        if status is None:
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
        except (aiohttp.ClientError, httpx.HTTPError, TimeoutError):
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

    def _sdk_submit_files(self, segments: tuple[SourceSegmentInput, ...]) -> str:
        from mineru import FileParam, MinerU  # type: ignore[import-untyped]

        files = {str(_filesystem_path(segment.path)): segment.data_id for segment in segments}
        with MinerU(self._token.get_secret_value()) as sdk:
            return cast(
                str,
                sdk.submit_batch(
                    list(files),
                    model=segments[0].model,
                    file_params={
                        path: FileParam(data_id=data_id) for path, data_id in files.items()
                    },
                ),
            )
