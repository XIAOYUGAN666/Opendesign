from __future__ import annotations

import os

import pytest

pytestmark = [pytest.mark.compatibility, pytest.mark.provider_live]

if os.getenv("RUN_KNOWLEDGE_PROVIDER_LIVE") != "1":
    pytest.skip("set RUN_KNOWLEDGE_PROVIDER_LIVE=1", allow_module_level=True)

from tests.compatibility.knowledge.conftest import safe_probe
from tests.compatibility.knowledge.fixtures import make_pdf
from tests.compatibility.knowledge.test_mineru_contract import poll_result, verify_archive


def record_terminal(result, record_property):
    import re

    record_property("terminal_done", int(result.get("state") == "done"))
    record_property("terminal_failed", int(result.get("state") == "failed"))
    code = str(result.get("err_code", ""))
    record_property("terminal_numeric_error", int(code) if re.fullmatch(r"-?\d+", code) else 0)
    # Do not report raw provider messages, even for a synthetic source.
    message = str(result.get("err_msg", "")).lower()
    for category, terms in {
        "page_limit": ("page", "页"),
        "byte_limit": ("size", "大小"),
        "quota": ("quota", "额度", "余额", "balance"),
    }.items():
        record_property("error_mentions_" + category, int(any(term in message for term in terms)))
    for limit in (200, 600):
        record_property(f"error_mentions_{limit}", int(str(limit) in message))


@pytest.mark.parametrize(
    ("pages", "oversized", "expected_codes"),
    [
        (201, False, {"-60006"}),
        (600, False, {"-60006"}),
        (601, False, {"-60006"}),
        (1, True, {"-60005"}),
        (601, True, {"-60005", "-60006"}),
    ],
    ids=[
        "page-overflow",
        "documented-600-rejected",
        "601-pages",
        "one-page-byte-overflow",
        "both-overflow",
    ],
)
def test_precision_rejects_over_limit_source(
    pages, oversized, expected_codes, mineru_client, tmp_path, record_property
):
    __tracebackhide__ = True
    with safe_probe("MinerU source limit"):
        from mineru.exceptions import MinerUError

        source = make_pdf(tmp_path / "synthetic.pdf", pages=pages, oversized=oversized)
        record_property("source_bytes", source.stat().st_size)
        try:
            result = poll_result(mineru_client, source)
            record_terminal(result, record_property)
            assert result["state"] == "failed"
            code = str(result.get("err_code", ""))
            if not code:
                # Official batch rows promise err_msg, not an err_code field.
                message = str(result.get("err_msg", "")).lower()
                page_rejection = (
                    any(term in message for term in ("page", "页")) and "200" in message
                )
                byte_rejection = (
                    any(term in message for term in ("size", "大小")) and "200" in message
                )
                record_property("batch_page_limit_rejection", int(page_rejection))
                record_property("batch_byte_limit_rejection", int(byte_rejection))
                assert ("-60006" in expected_codes and page_rejection) or (
                    "-60005" in expected_codes and byte_rejection
                )
                return
        except MinerUError as error:
            code = str(error.code)
        record_property("provider_error_code", code if code in expected_codes else "unexpected")
        assert code in expected_codes


def test_precision_page_range_on_601_page_source(mineru_client, tmp_path, record_property):
    __tracebackhide__ = True
    with safe_probe("MinerU source page range"):
        source = make_pdf(tmp_path / "synthetic.pdf", pages=601)
        result = poll_result(mineru_client, source, pages="1-1")
        assert result["state"] == "done"
        markdown, _ = verify_archive(
            mineru_client.download(result["full_zip_url"]), tmp_path / "extracted", record_property
        )
        assert "page 1" in markdown.lower()
        assert "page 2" not in markdown.lower()


def test_precision_accepts_200_pages(mineru_client, tmp_path, record_property):
    __tracebackhide__ = True
    with safe_probe("MinerU 200-page candidate limit"):
        source = make_pdf(tmp_path / "synthetic.pdf", pages=200)
        result = poll_result(mineru_client, source)
        record_terminal(result, record_property)
        assert result["state"] == "done"
        _, content_list = verify_archive(
            mineru_client.download(result["full_zip_url"]), tmp_path / "extracted", record_property
        )
        page_indices = {block["page_idx"] for block in content_list if "page_idx" in block}
        record_property("observed_page_count", len(page_indices))
        record_property("observed_min_page", min(page_indices, default=-1))
        record_property("observed_max_page", max(page_indices, default=-1))
        assert page_indices == set(range(200))


@pytest.mark.parametrize("file_count", [20, 200, 201])
def test_precision_batch_upload_slot_boundary(file_count, record_property, require_secret):
    __tracebackhide__ = True
    if file_count == 200 and os.getenv("RUN_KNOWLEDGE_EXTENDED_LIMITS") != "1":
        pytest.skip("200-file vendor characterization is outside the tested 20-file app cap")
    with safe_probe("MinerU batch upload slot boundary"):
        from uuid import uuid4

        import httpx

        prefix = uuid4().hex
        files = [
            {"name": f"synthetic-{index}.pdf", "data_id": f"{prefix}-{index}"}
            for index in range(file_count)
        ]
        # Reserve only: no 200-document paid parse or user bytes. Unused slots expire upstream.
        with httpx.Client(timeout=30, trust_env=False) as client:
            response = client.post(
                "https://mineru.net/api/v4/file-urls/batch",
                headers={"Authorization": "Bearer " + require_secret("MINERU_TOKEN")},
                json={"files": files, "model_version": "vlm"},
            )
        record_property("http_status", response.status_code)
        record_property("requested_slots", file_count)
        if response.status_code == 429:
            pytest.fail("MinerU HTTP 429: upload-slot capacity is inconclusive", pytrace=False)
        assert response.status_code == 200
        body = response.json()
        assert isinstance(body, dict)
        record_property("response_code", body["code"] if isinstance(body.get("code"), int) else 0)
        data = body.get("data") or {}
        record_property("data_is_object", int(isinstance(data, dict)))
        assert isinstance(data, dict)
        slots = data.get("file_urls", [])
        record_property("returned_slots", len(slots))
        if file_count <= 200:
            assert response.status_code == 200 and body["code"] == 0
            assert data.get("batch_id") and len(slots) == file_count
        else:
            assert body["code"] != 0 and not slots
