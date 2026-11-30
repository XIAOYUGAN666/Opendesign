from __future__ import annotations

import os
import time

import pytest

pytestmark = [pytest.mark.compatibility, pytest.mark.provider_live]

if os.getenv("RUN_KNOWLEDGE_PROVIDER_LIVE") != "1":
    pytest.skip("set RUN_KNOWLEDGE_PROVIDER_LIVE=1", allow_module_level=True)

from tests.compatibility.knowledge.conftest import safe_probe
from tests.compatibility.knowledge.fixtures import format_rows, make_format, make_rich_pdf


def poll_result(client, source, *, model="vlm", pages=None):
    __tracebackhide__ = True
    batch_id, data_id = client.submit(str(source), model=model, pages=pages)
    assert isinstance(batch_id, str) and batch_id
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        result = client.batch_result(batch_id, data_id)
        if result:
            progress = result.get("extract_progress")
            if progress:
                assert 0 <= progress["extracted_pages"] <= progress["total_pages"]
            if result["state"] in {"done", "failed"}:
                return result
        time.sleep(2)
    raise TimeoutError("bounded provider polling expired")


def verify_archive(raw, directory, record_property, *, model="vlm"):
    __tracebackhide__ = True
    import io
    import json
    import stat
    import zipfile
    from pathlib import PurePosixPath

    from src.modules.knowledge.provider_policy import ARCHIVE_POLICY

    assert isinstance(raw, bytes) and raw
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        assert 0 < len(entries) <= ARCHIVE_POLICY.max_entries
        assert len({name.casefold() for name in names}) == len(names)
        assert sum(entry.file_size for entry in entries) <= ARCHIVE_POLICY.max_total_expanded_bytes
        for entry in entries:
            path = PurePosixPath(entry.filename)
            assert not path.is_absolute() and ".." not in path.parts
            assert "\\" not in entry.filename and ":" not in entry.filename
            assert len(path.parts) <= ARCHIVE_POLICY.max_path_depth
            assert stat.S_IFMT(entry.external_attr >> 16) in {0, stat.S_IFREG, stat.S_IFDIR}
            assert entry.file_size <= ARCHIVE_POLICY.max_single_entry_bytes
            assert (
                entry.file_size / max(1, entry.compress_size)
                <= ARCHIVE_POLICY.max_compression_ratio
            )
        record_property("zip_entry_count", len(entries))
        record_property("zip_largest_entry_bytes", max(entry.file_size for entry in entries))
        record_property("zip_total_expanded_bytes", sum(entry.file_size for entry in entries))
        record_property("zip_max_depth", max(len(PurePosixPath(name).parts) for name in names))
        record_property(
            "zip_max_ratio", max(e.file_size / max(1, e.compress_size) for e in entries)
        )
        directory.mkdir(parents=True, exist_ok=True)
        (directory.parent / "full.zip").write_bytes(raw)
        archive.extractall(directory)
        for entry in entries:
            if not entry.is_dir():
                assert (directory / entry.filename).read_bytes() == archive.read(entry)
    markdown_files = list(directory.rglob("full.md"))
    content_files = list(directory.rglob("*_content_list.json"))
    assert len(markdown_files) == 1
    markdown = markdown_files[0].read_text(encoding="utf-8")
    assert markdown.strip()
    if model == "html":
        html_files = list(directory.rglob("main.html"))
        assert len(html_files) == 1 and html_files[0].read_text(encoding="utf-8").strip()
        # HTML has no promised PDF content-list schema. Preserve any extra files unchanged.
        return markdown, []
    assert len(content_files) == 1
    content_list = json.loads(content_files[0].read_text(encoding="utf-8"))
    assert markdown and isinstance(content_list, list) and content_list
    # Retain complete unknown shapes in the private extracted ZIP; only counts leave the probe.
    record_property("content_block_count", len(content_list))
    record_property("content_distinct_key_count", len({k for b in content_list for k in b}))
    return markdown, content_list


@pytest.mark.parametrize("row", format_rows(), ids=lambda row: row["id"])
def test_precision_format_upload_poll_and_complete_archive(
    row, mineru_client, tmp_path, record_property
):
    __tracebackhide__ = True
    if row["generator"] is None:
        pytest.fail(f"reviewed synthetic {row['id']} fixture is pending", pytrace=False)
    with safe_probe("MinerU Precision format"):
        source = make_format(row, tmp_path)
        model = "html" if row["generator"] == "html" else "vlm"
        result = poll_result(mineru_client, source, model=model)
        record_property("format_terminal_done", int(result["state"] == "done"))
        record_property("format_terminal_failed", int(result["state"] == "failed"))
        error_message = str(result.get("err_msg", "")).lower()
        for category, terms in {
            "format": ("format", "格式"),
            "conversion": ("convert", "转换"),
            "quota": ("quota", "额度", "余额"),
        }.items():
            record_property("format_error_" + category, int(any(t in error_message for t in terms)))
        assert result["state"] == "done"
        verify_archive(
            mineru_client.download(result["full_zip_url"]),
            tmp_path / "extracted",
            record_property,
            model=model,
        )


def test_rich_pdf_preserves_pages_and_referenced_assets(mineru_client, tmp_path, record_property):
    __tracebackhide__ = True
    with safe_probe("MinerU rich synthetic PDF"):
        source = make_rich_pdf(tmp_path / "rich.pdf")
        result = poll_result(mineru_client, source)
        assert result["state"] == "done"
        extracted = tmp_path / "extracted"
        markdown, blocks = verify_archive(
            mineru_client.download(result["full_zip_url"]), extracted, record_property
        )
        assert {block["page_idx"] for block in blocks} == {0, 1, 2}
        known_types = {
            "text",
            "image",
            "chart",
            "table",
            "equation",
            "code",
            "list",
            "header",
            "footer",
            "page_number",
        }
        for kind in sorted(known_types):
            record_property(f"rich_{kind}_blocks", sum(b.get("type") == kind for b in blocks))
        record_property("rich_other_blocks", sum(b.get("type") not in known_types for b in blocks))
        content_file = next(extracted.rglob("*_content_list.json"))
        references = [b["img_path"] for b in blocks if b.get("img_path")]
        assert len(references) >= 2
        for reference in references:
            # The ZIP validator already checks archive member names. Also constrain
            # provider-supplied references before touching the extracted filesystem.
            from pathlib import PurePosixPath

            relative = PurePosixPath(reference)
            assert not relative.is_absolute() and ".." not in relative.parts
            assert "\\" not in reference and ":" not in reference
            asset = content_file.parent.joinpath(*relative.parts)
            assert asset.is_file() and asset.stat().st_size > 0
        assert known_types - {"list"} <= {b.get("type") for b in blocks}
        # Markdown intentionally omits some auxiliary material. The preserved JSON
        # (not Markdown alone) is the source for future complete normalization.
        for kind in ("header", "footer", "page_number"):
            assert {b["page_idx"] for b in blocks if b.get("type") == kind} == {0, 1, 2}
        assert len(list(extracted.rglob("*_content_list_v2.json"))) == 1
        assert len(list(extracted.rglob("layout.json"))) == 1
        assert "moment" in markdown and "15" in markdown
        record_property("rich_asset_reference_count", len(references))


def test_public_https_synthetic_html_returns_complete_archive(
    mineru_client, tmp_path, record_property
):
    __tracebackhide__ = True
    with safe_probe("MinerU public HTTPS synthetic HTML"):
        import base64
        from urllib.parse import quote

        import httpx

        source = make_format({"extension": ".html", "generator": "html"}, tmp_path)
        expected = source.read_bytes()
        # Official httpbin echo endpoint: only generated, non-sensitive bytes.
        encoded = base64.urlsafe_b64encode(expected).decode("ascii")
        url = "https://httpbin.org/base64/" + quote(encoded, safe="")
        with httpx.Client(timeout=30, trust_env=False, follow_redirects=False) as client:
            fetched = client.get(url)
        record_property("source_http_status", fetched.status_code)
        record_property("source_bytes_match", int(fetched.content == expected))
        assert fetched.status_code == 200
        assert fetched.headers["content-type"].startswith("text/html")
        assert fetched.content == expected
        task_id, data_id = mineru_client.submit_url(url)
        record_property("single_task_submitted", 1)
        deadline = time.monotonic() + 600
        while time.monotonic() < deadline:
            result = mineru_client.task_result(task_id, data_id)
            if result["state"] in {"done", "failed"}:
                break
            time.sleep(2)
        else:
            raise TimeoutError("bounded provider URL polling expired")
        record_property("single_task_done", int(result["state"] == "done"))
        assert result["state"] == "done"
        markdown, _ = verify_archive(
            mineru_client.download(result["full_zip_url"]),
            tmp_path / "extracted",
            record_property,
            model="html",
        )
        assert "Synthetic" in markdown and "Steel beam" in markdown


def test_twenty_file_batch_correlates_every_document_and_archive(
    mineru_client, require_secret, tmp_path, record_property
):
    __tracebackhide__ = True
    with safe_probe("MinerU twenty-file application batch"):
        from uuid import uuid4

        import httpx
        from mineru import FileParam, MinerU

        from tests.compatibility.knowledge.fixtures import make_pdf

        sources, params = [], {}
        for index in range(20):
            source = str(make_pdf(tmp_path / f"synthetic-{index}.pdf"))
            sources.append(source)
            params[source] = FileParam(data_id=uuid4().hex)
        expected_ids = {param.data_id for param in params.values()}
        with MinerU(require_secret("MINERU_TOKEN")) as sdk:
            batch_id = sdk.submit_batch(sources, model="vlm", file_params=params)
        deadline = time.monotonic() + 600
        with httpx.Client(timeout=30, trust_env=False) as client:
            while time.monotonic() < deadline:
                response = client.get(
                    f"https://mineru.net/api/v4/extract-results/batch/{batch_id}",
                    headers={"Authorization": "Bearer " + require_secret("MINERU_TOKEN")},
                )
                response.raise_for_status()
                body = response.json()
                assert body["code"] == 0 and body["data"]["batch_id"] == batch_id
                rows = body["data"].get("extract_result", [])
                if rows:
                    assert len(rows) == 20 and {row["data_id"] for row in rows} == expected_ids
                    assert all(row["state"] != "failed" for row in rows)
                    if all(row["state"] == "done" for row in rows):
                        break
                time.sleep(2)
            else:
                raise TimeoutError("bounded twenty-file polling expired")
        for index, row in enumerate(rows):
            verify_archive(
                mineru_client.download(row["full_zip_url"]),
                tmp_path / f"result-{index}" / "extracted",
                lambda key, value, ordinal=index: record_property(f"batch_{ordinal}_{key}", value),
            )
        record_property("complete_batch_documents", len(rows))
