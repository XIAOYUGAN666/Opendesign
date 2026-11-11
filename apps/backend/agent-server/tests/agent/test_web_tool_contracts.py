from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.agent.params.tools.schemas import (
    WebFetchInput,
    WebFetchResult,
    WebReadArtifactV1,
    WebSearchInput,
    validate_public_web_url,
)


def test_input_bounds_and_unicode():
    assert WebSearchInput(query="中文 API site:docs.langchain.com").count == 8
    assert WebSearchInput(query="api", count=50, localization="8.8.8.8").count == 50
    assert WebFetchInput(url="https://docs.langchain.com/").model_dump() == {"url": "https://docs.langchain.com/"}
    assert WebSearchInput(query="🪵" * 128).query == "🪵" * 128
    for kwargs in ({"query": ""}, {"query": " \n\t"}, {"query": "x" * 129},
                   {"query": "api", "count": True}, {"query": "api", "count": 51},
                   {"query": "api", "localization": "127.0.0.1"},
                   {"query": "api", "count": 0}, {"query": "api", "count": "5"},
                   {"query": "api", "unknown": 1}):
        with pytest.raises(ValidationError):
            WebSearchInput(**kwargs)
    for kwargs in ({"max_chars": True}, {"max_chars": 0}, {"max_chars": 20001},
                   {"start_char": -1}, {"start_char": False}, {"unknown": 1}):
        with pytest.raises(ValidationError):
            WebFetchInput(url="https://docs.langchain.com/", **kwargs)


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "ftp://example.com/a", "https://user:pass@example.com/",
    "http://localhost/", "http://a.localhost/", "http://computer.local/",
    "http://host.internal/", "http://printer.lan/", "http://metadata/",
    "http://127.0.0.1/", "http://10.0.0.1/", "http://169.254.169.254/",
    "http://100.64.0.1/", "http://0.0.0.0/", "http://192.0.2.1/",
    "http://[::1]/", "http://[::ffff:8.8.8.8]/", "http://[fc00::1]/",
    "http://2130706433/", "http://127.1/", "http://0177.0.0.1/", "http://0x7f000001/",
    "http://%65xample.com/", "https://example.com\\@localhost/",
    "https://example.com/?api_key=hidden", "https://example.com/?access_token=hidden",
    "https://example.com/?%61pi-key=hidden", "https://example.com/?X-Amz-Signature=hidden",
    "https://example.com/\n", "https://example.com/%0a", "https://example.com/" + "a" * 8192,
    "http://１２７.０.０.１/", "http://127。0。0。1/", "http://foo。localhost/",
    "http://foo．local/", "http://１２７｡１/", "http://０ｘ７ｆ０００００１/",
])
def test_public_url_rejection(url):
    with pytest.raises(ValueError):
        validate_public_web_url(url)
    with pytest.raises(ValidationError):
        WebFetchInput(url=url)


@pytest.mark.parametrize("url", [
    "https://docs.langchain.com/oss/python?version=1&lang=zh",
    "https://例子.中国/文档", "http://8.8.8.8/", "https://[2606:4700:4700::1111]/",
    "https://ＤＯＣＳ。langchain.com/文档",
])
def test_public_urls_preserved(url):
    assert validate_public_web_url(url) == url


def test_artifact_contains_only_bounded_result():
    result = WebFetchResult(
        url="https://docs.langchain.com/", title="Docs", content="中文🪵",
        fetched_at=datetime.now(timezone.utc), content_sha256="a" * 64,
        total_chars=3, start_char=0, end_char=3, next_start_char=None,
    )
    artifact = WebReadArtifactV1(result=result)
    assert artifact.model_dump()["kind"] == "web-read"
    assert artifact.model_dump()["version"] == 1
    assert artifact.result.content == "中文🪵"
    with pytest.raises(ValidationError):
        WebReadArtifactV1(result=result, raw_body="hidden")
    with pytest.raises(ValidationError):
        WebReadArtifactV1(result=result, version=True)
