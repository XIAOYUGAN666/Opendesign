from __future__ import annotations

import asyncio
import os
import time
import zipfile
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

import src.modules.knowledge.integrations.mineru as mineru_module
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.ingestion.sources.url import AioHttpPinnedTransport, PublicWebPageSource
from src.modules.knowledge.integrations.mineru import (
    MinerUClient,
    MinerUProviderError,
    MinerUState,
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
    assert submission.kind == "batch"
    assert submission.batch_id == "batch-safe"
    assert submission.data_id == "segment-safe"
    assert submission.task_id is None
    assert "secret" not in repr(client)
    assert submitter.calls == [(source, "vlm", "segment-safe")]


@pytest.mark.asyncio
async def test_webpage_submit_and_poll_use_official_tagged_identity() -> None:
    data_id: str | None = None

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal data_id
        if request.method == "POST":
            body = request.content.decode()
            assert "token=private" in body
            data_id = request.content.decode().split('"data_id":"', 1)[1].split('"', 1)[0]
            return httpx.Response(200, json={"code": 0, "data": {"task_id": "task-safe"}})
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": {
                    "task_id": "task-safe",
                    "data_id": data_id,
                    "state": "done",
                    "full_zip_url": "https://cdn-mineru.openxlab.org.cn/result.zip",
                },
            },
        )

    api = httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False)
    client = MinerUClient(SecretStr("secret"), api=api)
    source = PublicWebPageSource(
        SecretStr("https://example.com/page?token=private"),
        "https://example.com/page",
        "a" * 64,
    )
    submission = await client.submit_webpage(source)
    status = await client.poll(submission)
    await client.close()
    assert submission.kind == "url" and submission.task_id == "task-safe"
    assert status.state is MinerUState.SUCCEEDED
    assert status.artifact_url is not None
    assert "private" not in repr(source)
    assert "result.zip" not in repr(status)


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
        await client.submit_webpage(
            PublicWebPageSource(SecretStr("https://example.com"), "https://example.com/", "a" * 64)
        )
    await client.close()
    assert raised.value.category is category
    assert raised.value.retry_after_seconds == (7 if status_code == 429 else None)
    assert "provider-private-response" not in repr(raised.value)


@pytest.mark.asyncio
async def test_save_all_rejects_corrupt_archive(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "mineru.net":
            return httpx.Response(
                200,
                json={
                    "code": 0,
                    "data": {
                        "task_id": "task-safe",
                        "data_id": "data-safe",
                        "state": "done",
                        "full_zip_url": "https://cdn-mineru.openxlab.org.cn/result.zip",
                    },
                },
            )
        return httpx.Response(200, content=b"not a zip")

    api = httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False)
    client = MinerUClient(SecretStr("secret"), api=api)
    submission = client.url_submission("task-safe", "data-safe")
    with pytest.raises(MinerUProviderError) as raised:
        await client.save_all(submission, tmp_path / "output")
    await client.close()
    assert raised.value.category is KnowledgeErrorCategory.MINERU_OUTPUT_INVALID
    assert not (tmp_path / "output" / "raw-result.zip").exists()


@pytest.mark.asyncio
async def test_save_all_keeps_complete_raw_zip_without_forwarding_auth(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "mineru.net":
            return httpx.Response(
                200,
                json={
                    "code": 0,
                    "data": {
                        "task_id": "task-safe",
                        "data_id": "data-safe",
                        "state": "done",
                        "full_zip_url": "https://cdn-mineru.openxlab.org.cn/result.zip",
                    },
                },
            )
        assert "authorization" not in request.headers
        return httpx.Response(200, content=_valid_zip())

    api = httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False)
    client = MinerUClient(SecretStr("secret"), api=api)
    result = await client.save_all(
        client.url_submission("task-safe", "data-safe"), tmp_path / "output"
    )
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
            return httpx.Response(
                200,
                json={
                    "code": 0,
                    "data": {
                        "task_id": "task-safe",
                        "data_id": "data-safe",
                        "state": "done",
                        "full_zip_url": "https://cdn-mineru.openxlab.org.cn/result.zip",
                    },
                },
            )
        return httpx.Response(200, stream=BrokenStream())

    api = httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False)
    client = MinerUClient(SecretStr("secret"), api=api)
    with pytest.raises(MinerUProviderError) as raised:
        await client.save_all(client.url_submission("task-safe", "data-safe"), tmp_path / "output")
    await client.close()
    assert raised.value.category is KnowledgeErrorCategory.MINERU_UNAVAILABLE
    assert not list((tmp_path / "output").glob("raw-result.*"))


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
    finally:
        await client.close()
