from __future__ import annotations

import asyncio
import os
import time
import zipfile
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path

import aiohttp
import httpx
import pytest
from pydantic import SecretStr

import src.modules.knowledge.integrations.mineru as mineru_module
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.ingestion.sources.url import AioHttpPinnedTransport, HttpHop
from src.modules.knowledge.integrations.concurrency import ConcurrencyLimitedMinerU
from src.modules.knowledge.integrations.mineru import (
    MinerUClient,
    MinerUProviderError,
    MinerUState,
    MinerUStatus,
    MinerUSubmission,
    SourceSegmentInput,
)


@dataclass
class FakeSubmitter:
    calls: list[tuple[Path, str, str]] = field(default_factory=list)

    def __call__(self, path: Path, model: str, data_id: str) -> str:
        self.calls.append((path, model, data_id))
        return "batch-safe"


def test_client_uses_only_an_explicit_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    class FakeApi:
        pass

    def build_client(**kwargs: object) -> FakeApi:
        captured.update(kwargs)
        return FakeApi()

    monkeypatch.setattr(mineru_module.httpx, "AsyncClient", build_client)
    client = MinerUClient(
        SecretStr("secret"),
        proxy_url=SecretStr("http://127.0.0.1:7897"),
    )
    assert captured == {
        "timeout": 30,
        "trust_env": False,
        "proxy": "http://127.0.0.1:7897",
    }
    assert "7897" not in repr(client)


@pytest.mark.asyncio
async def test_file_submission_preserves_batch_and_caller_data_identity(tmp_path: Path) -> None:
    source = tmp_path / "segment.pdf"
    source.write_bytes(b"%PDF-1.7\nfixture")
    submitter = FakeSubmitter()
    client = MinerUClient(SecretStr("secret"), file_submitter=submitter)
    submission = await client.submit_file(SourceSegmentInput(source, "segment-safe", "vlm"))
    assert submission.batch_id == "batch-safe"
    assert submission.data_id == "segment-safe"
    assert "secret" not in repr(client)
    assert submitter.calls == [(source, "vlm", "segment-safe")]


@pytest.mark.asyncio
async def test_mixed_format_submissions_keep_parser_route_and_identity(tmp_path: Path) -> None:
    submitter = FakeSubmitter()
    client = MinerUClient(SecretStr("secret"), file_submitter=submitter)
    pdf = SourceSegmentInput(tmp_path / "source.pdf", "pdf-data", "vlm")
    html = SourceSegmentInput(tmp_path / "source.html", "html-data", "html")
    try:
        results = await asyncio.gather(client.submit_file(pdf), client.submit_file(html))
    finally:
        await client.close()
    assert {result.data_id for result in results} == {"pdf-data", "html-data"}
    assert set(submitter.calls) == {(pdf.path, "vlm", "pdf-data"), (html.path, "html", "html-data")}


def _batch_done() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "code": 0,
            "data": {
                "batch_id": "batch-safe",
                "extract_result": [
                    {
                        "data_id": "data-safe",
                        "state": "done",
                        "full_zip_url": "https://cdn-mineru.openxlab.org.cn/result.zip",
                    }
                ],
            },
        },
    )


@pytest.mark.asyncio
async def test_batch_submission_and_poll_use_one_provider_call_and_keep_item_results(
    tmp_path: Path,
) -> None:
    sources = (
        SourceSegmentInput(tmp_path / "part-1.pdf", "one"),
        SourceSegmentInput(tmp_path / "part-2.pdf", "two"),
    )
    submissions = []
    polls = []

    def submit(group: tuple[SourceSegmentInput, ...]) -> str:
        submissions.append(group)
        return "batch-safe"

    def respond(request: httpx.Request) -> httpx.Response:
        polls.append(request.url.path)
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": {
                    "batch_id": "batch-safe",
                    "extract_result": [
                        {"data_id": "two", "state": "failed", "err_msg": "invalid document"},
                        {
                            "data_id": "one",
                            "state": "done",
                            "full_zip_url": "https://cdn-mineru.openxlab.org.cn/result.zip",
                        },
                    ],
                },
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as api:
        client = MinerUClient(SecretStr("secret"), api=api, batch_submitter=submit)
        accepted = await client.submit_files(sources)
        results = await client.poll_batch(accepted)
    assert submissions == [sources]
    assert accepted == (
        MinerUSubmission("one", "batch-safe"),
        MinerUSubmission("two", "batch-safe"),
    )
    assert len(polls) == 1
    assert (
        isinstance(results["one"], MinerUStatus) and results["one"].state is MinerUState.SUCCEEDED
    )
    assert isinstance(results["two"], MinerUProviderError)
    assert results["two"].category is KnowledgeErrorCategory.MINERU_PARSE_FAILED


@pytest.mark.asyncio
async def test_concurrent_jobs_share_mineru_submission_and_poll(tmp_path: Path) -> None:
    submitted = []
    calls = 0

    def submit(group):
        submitted.append(group)
        return "batch-safe"

    async def respond(_request):
        nonlocal calls
        calls += 1
        await asyncio.sleep(0)
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": {
                    "batch_id": "batch-safe",
                    "extract_result": [
                        {"data_id": "first", "state": "running", "progress": 10},
                        {"data_id": "second", "state": "running", "progress": 40},
                    ],
                },
            },
        )

    sources = (
        SourceSegmentInput(tmp_path / "first.pdf", "first"),
        SourceSegmentInput(tmp_path / "second.pdf", "second"),
    )
    api = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    client = ConcurrencyLimitedMinerU(
        MinerUClient(SecretStr("secret"), api=api, batch_submitter=submit), limit=2
    )
    try:
        receipts = await asyncio.gather(*(client.submit_file(source) for source in sources))
        statuses = await asyncio.gather(*(client.poll(receipt) for receipt in receipts))
    finally:
        await client.close()
    assert submitted == [sources]
    assert calls == 1 and [status.progress for status in statuses] == [10, 40]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "category"),
    [
        (401, KnowledgeErrorCategory.MINERU_AUTH_FAILED),
        (429, KnowledgeErrorCategory.MINERU_RATE_LIMITED),
        (503, KnowledgeErrorCategory.MINERU_UNAVAILABLE),
    ],
)
async def test_http_failures_map_once_without_raw_response(
    status_code: int, category: KnowledgeErrorCategory
) -> None:
    api = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                status_code,
                text="provider-private-response",
                headers={"Retry-After": "7"} if status_code == 429 else None,
            )
        ),
        trust_env=False,
    )
    client = MinerUClient(SecretStr("secret"), api=api)
    with pytest.raises(MinerUProviderError) as raised:
        await client.poll(MinerUSubmission("data-safe", "batch-safe"))
    await client.close()
    assert raised.value.category is category
    assert raised.value.retry_after_seconds == (7 if status_code == 429 else None)
    assert "provider-private-response" not in repr(raised.value)


@pytest.mark.asyncio
async def test_batch_poll_reads_extracted_page_progress() -> None:
    raw = {
        "data_id": "data-safe",
        "state": "running",
        "extract_progress": {"extracted_pages": 116, "total_pages": 117},
    }
    response = httpx.Response(
        200, json={"code": 0, "data": {"batch_id": "batch-safe", "extract_result": [raw]}}
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: response)) as api:
        client = MinerUClient(SecretStr("secret"), api=api)
        status = await client.poll(MinerUSubmission("data-safe", "batch-safe"))
    assert status == MinerUStatus(MinerUState.PROCESSING, 99)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("message", "category", "resubmit"),
    [
        ("parsing failed, please try again later", KnowledgeErrorCategory.MINERU_UNAVAILABLE, True),
        ("invalid document", KnowledgeErrorCategory.MINERU_PARSE_FAILED, False),
    ],
)
async def test_batch_poll_preserves_distinction_between_transient_and_permanent_failure(
    message: str, category: KnowledgeErrorCategory, resubmit: bool
) -> None:
    raw = {"data_id": "data-safe", "state": "failed", "err_msg": message}
    response = httpx.Response(
        200, json={"code": 0, "data": {"batch_id": "batch-safe", "extract_result": [raw]}}
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: response)) as api:
        client = MinerUClient(SecretStr("secret"), api=api)
        with pytest.raises(MinerUProviderError) as raised:
            await client.poll(MinerUSubmission("data-safe", "batch-safe"))
    assert raised.value.category is category
    assert raised.value.resubmit is resubmit


@pytest.mark.asyncio
async def test_save_all_rejects_corrupt_archive(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "mineru.net":
            return _batch_done()
        return httpx.Response(200, content=b"not a zip")

    api = httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False)
    client = MinerUClient(SecretStr("secret"), api=api)
    submission = MinerUSubmission("data-safe", "batch-safe")
    with pytest.raises(MinerUProviderError) as raised:
        await client.save_all(submission, tmp_path / "output")
    await client.close()
    assert raised.value.category is KnowledgeErrorCategory.MINERU_OUTPUT_INVALID
    assert not (tmp_path / "output" / "raw-result.zip").exists()


@pytest.mark.asyncio
async def test_save_all_keeps_complete_raw_zip_without_forwarding_auth(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "mineru.net":
            return _batch_done()
        assert "authorization" not in request.headers
        return httpx.Response(200, content=_valid_zip())

    api = httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False)
    client = MinerUClient(SecretStr("secret"), api=api)
    result = await client.save_all(MinerUSubmission("data-safe", "batch-safe"), tmp_path / "output")
    await client.close()
    assert result.raw_archive.read_bytes() == _valid_zip()


@pytest.mark.asyncio
async def test_save_all_removes_partial_archive_after_transport_failure(tmp_path: Path) -> None:
    class BrokenStream(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            yield b"PK\x03\x04partial"
            raise httpx.ReadError("synthetic interrupted stream")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "mineru.net":
            return _batch_done()
        return httpx.Response(200, stream=BrokenStream())

    api = httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False)
    client = MinerUClient(SecretStr("secret"), api=api)
    with pytest.raises(MinerUProviderError) as raised:
        await client.save_all(MinerUSubmission("data-safe", "batch-safe"), tmp_path / "output")
    await client.close()
    assert raised.value.category is KnowledgeErrorCategory.MINERU_UNAVAILABLE
    assert not list((tmp_path / "output").glob("raw-result.*"))


@pytest.mark.asyncio
async def test_pinned_download_truncation_is_retryable(tmp_path: Path) -> None:
    class TruncatedResponse:
        hop = HttpHop(status=200, headers={})

        async def iter_bytes(self) -> AsyncIterator[bytes]:
            yield b"PK\x03\x04partial"
            raise aiohttp.ClientPayloadError("synthetic truncated archive")

        async def close(self) -> None:
            pass

    class TruncatedTransport:
        async def open(self, url: SecretStr, approved_addresses: tuple[str, ...]):
            return TruncatedResponse()

    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: _batch_done())) as api:
        client = MinerUClient(SecretStr("secret"), api=api, artifact_transport=TruncatedTransport())
        with pytest.raises(MinerUProviderError) as raised:
            await client.save_all(MinerUSubmission("data-safe", "batch-safe"), tmp_path)
    assert raised.value.category is KnowledgeErrorCategory.MINERU_UNAVAILABLE
    assert not list(tmp_path.iterdir())


def _valid_zip() -> bytes:
    from io import BytesIO

    stream = BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("full.md", "content")
        archive.writestr("main.html", "<p>content</p>")
    return stream.getvalue()


@pytest.mark.provider_live
@pytest.mark.skipif(
    os.getenv("RUN_KNOWLEDGE_PROVIDER_LIVE") != "1",
    reason="set RUN_KNOWLEDGE_PROVIDER_LIVE=1",
)
@pytest.mark.asyncio
async def test_live_mineru_client_file_submit_poll_and_raw_archive(tmp_path: Path) -> None:
    token = SecretStr(os.environ.get("MINERU_TOKEN", ""))
    if not token.get_secret_value():
        pytest.fail("live probe requires MINERU_TOKEN", pytrace=False)
    from reportlab.pdfgen.canvas import Canvas

    source = tmp_path / "live.pdf"
    canvas = Canvas(str(source))
    canvas.drawString(72, 720, "Synthetic OpenDesign MinerU runtime contract")
    canvas.save()
    cdn_ip = os.environ.get("KNOWLEDGE_TEST_CDN_IP", "").strip()
    client = MinerUClient(
        token,
        artifact_transport=AioHttpPinnedTransport(total_timeout_seconds=120) if cdn_ip else None,
        artifact_addresses=(cdn_ip,) if cdn_ip else (),
    )
    try:
        submission = await client.submit_file(SourceSegmentInput(source, "runtime-live"))
        deadline = time.monotonic() + 600
        while time.monotonic() < deadline:
            status = await client.poll(submission)
            if status.state is MinerUState.SUCCEEDED:
                break
            await asyncio.sleep(2)
        else:
            pytest.fail("bounded MinerU runtime polling expired", pytrace=False)
        result = await client.save_all(submission, tmp_path / "result")
        assert result.raw_archive.is_file() and result.raw_archive.stat().st_size > 0
        from uuid import uuid4

        from src.modules.knowledge.artifacts.archive import SafeArchiveExtractor
        from src.modules.knowledge.ingestion.stages.parse import MinerUParseStage
        from src.modules.knowledge.provider_policy import ARCHIVE_POLICY

        knowledge_root = tmp_path / "knowledge"
        extracted = knowledge_root / "staging" / str(uuid4()) / "verified"
        records = SafeArchiveExtractor(knowledge_root, ARCHIVE_POLICY).extract(
            result.raw_archive, extracted
        )
        MinerUParseStage._validate_output(extracted, records, is_webpage=False)
    finally:
        await client.close()
