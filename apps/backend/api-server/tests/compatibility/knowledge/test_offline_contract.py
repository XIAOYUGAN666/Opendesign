from __future__ import annotations

import builtins
import json
import runpy
import subprocess
import sys
import traceback
from pathlib import Path

import pytest


def test_ranking_fixture_keeps_three_distinct_images_and_stable_order():
    import base64
    import io

    from PIL import Image

    from tests.compatibility.knowledge.fixtures import ranking_inputs

    inputs = ranking_inputs()
    assert inputs == ranking_inputs() and len(inputs) == 9
    assert [item["content"][0]["text"] for item in inputs[:3]] == [
        "A red square on a white background.",
        "A blue circle on a white background.",
        "A green triangle on a white background.",
    ]
    for index, expected in enumerate(((255, 0, 0), (0, 0, 255), (0, 128, 0))):
        url = inputs[index + 3]["content"][0]["image_url"]["url"]
        picture = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))
        assert picture.getpixel((128, 128)) == expected
        assert inputs[index + 6]["content"] == [
            inputs[index]["content"][0],
            inputs[index + 3]["content"][0],
        ]


def test_rich_pdf_contains_real_assets_and_all_synthetic_sections(tmp_path):
    from pypdf import PdfReader

    from tests.compatibility.knowledge.fixtures import make_rich_pdf

    reader = PdfReader(make_rich_pdf(tmp_path / "rich.pdf"))
    assert len(reader.pages) == 3
    text = "\n".join(page.extract_text() for page in reader.pages)
    for marker in (
        "SYNTHETIC ENGINEERING",
        "Beam diagram",
        "Load chart",
        "Load case",
        "def moment",
    ):
        assert marker in text
    assert sum(len(page.images) for page in reader.pages) == 2


@pytest.mark.parametrize("module", ["mineru", "embedding_contracts", "qdrant", "source_limits"])
def test_live_modules_skip_before_importing_any_provider(monkeypatch, module):
    monkeypatch.delenv("RUN_KNOWLEDGE_PROVIDER_LIVE", raising=False)
    monkeypatch.delenv("RUN_KNOWLEDGE_QDRANT_LIVE", raising=False)
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert name.split(".")[0] not in {
            "mineru",
            "qdrant_client",
            "fastembed",
            "langchain_openai",
            "httpx",
            "PIL",
            "pypdf",
        }, "a disabled live module imported a provider"
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    filename = (
        f"test_{module}_contract.py" if module in {"mineru", "qdrant"} else f"test_{module}.py"
    )
    with pytest.raises(pytest.skip.Exception, match="set RUN_KNOWLEDGE_"):
        runpy.run_path(str(Path(__file__).with_name(filename)))


def test_pinned_provider_interfaces_and_tenant_idf_are_available():
    import inspect

    from fastembed import SparseTextEmbedding
    from langchain_core.documents import Document
    from langchain_openai import OpenAIEmbeddings
    from langchain_qdrant import QdrantVectorStore
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from mineru import MinerU
    from mineru.exceptions import MinerUError
    from qdrant_client import models

    assert {"source", "model", "pages"} <= set(inspect.signature(MinerU.submit).parameters)
    assert callable(MinerU.get_batch) and issubclass(MinerUError, Exception)
    assert callable(SparseTextEmbedding.embed)
    assert callable(OpenAIEmbeddings.embed_documents)
    assert callable(QdrantVectorStore.add_documents)
    chunks = RecursiveCharacterTextSplitter(chunk_size=10, chunk_overlap=0).split_documents(
        [Document(page_content="steel beam load", metadata={"block": 1})]
    )
    assert " ".join(chunk.page_content for chunk in chunks) == "steel beam load"
    assert all(chunk.metadata == {"block": 1} for chunk in chunks)
    scope = models.Filter(
        must=[
            models.FieldCondition(
                key="knowledge_base_id", match=models.MatchValue(value="synthetic-tenant")
            )
        ]
    )
    params = models.SearchParams(idf=models.IdfCorpusParams(corpus=scope))
    assert params.model_dump(exclude_none=True)["idf"] == {
        "corpus": {"must": [{"key": "knowledge_base_id", "match": {"value": "synthetic-tenant"}}]}
    }


def test_synthetic_pdf_contains_all_numbered_pages(tmp_path):
    from pypdf import PdfReader

    from tests.compatibility.knowledge.fixtures import make_pdf

    source = make_pdf(tmp_path / "synthetic.pdf", pages=3)
    reader = PdfReader(source)
    assert len(reader.pages) == 3
    for index, page in enumerate(reader.pages):
        assert f"page {index + 1}" in page.extract_text()
        assert "The applied service load" in page.extract_text()
        assert "Load case" in page.extract_text()


@pytest.mark.parametrize("extension", ["docx", "pptx", "xlsx"])
def test_ooxml_fixtures_have_content_and_no_external_links(tmp_path, extension):
    from zipfile import ZipFile

    from tests.compatibility.knowledge.fixtures import make_format

    source = make_format({"extension": f".{extension}", "generator": extension}, tmp_path)
    with ZipFile(source) as archive:
        xml = b" ".join(archive.read(name) for name in archive.namelist() if name.endswith(".xml"))
        assert b"Synthetic" in xml and b"Load case" in xml
        from xml.etree import ElementTree

        properties = ElementTree.fromstring(archive.read("docProps/core.xml"))
        modified_by = properties.find(
            "{http://schemas.openxmlformats.org/package/2006/metadata/core-properties}lastModifiedBy"
        )
        assert modified_by is not None and modified_by.text == "Synthetic fixture generator"
        for name in archive.namelist():
            if name.endswith(".rels"):
                assert b'TargetMode="External"' not in archive.read(name)


def test_fixture_manifest_does_not_claim_pending_formats_are_verified():
    from src.modules.knowledge.provider_policy import MINERU_POLICY
    from tests.compatibility.knowledge.fixtures import MANIFEST_PATH

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    rows = manifest["formats"]
    assert len({row["id"] for row in rows}) == len(rows)
    assert {
        row["extension"] for row in rows if not row["conditional"]
    } == MINERU_POLICY.accepted_extensions


@pytest.mark.parametrize(
    ("extension", "native_stream"),
    [("doc", "WordDocument"), ("ppt", "PowerPoint Document"), ("xls", "Workbook")],
)
def test_reviewed_legacy_fixture_is_native_and_contains_only_synthetic_attribution(
    tmp_path, extension, native_stream
):
    import hashlib

    import olefile

    from tests.compatibility.knowledge.fixtures import format_rows, make_format

    row = next(row for row in format_rows() if row["id"] == extension)
    source = make_format(row, tmp_path)
    raw = source.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == row["sha256"]
    assert raw.startswith(bytes.fromhex("d0cf11e0a1b11ae1"))
    with olefile.OleFileIO(source) as ole:
        assert ole.exists(native_stream)
        assert not any("vba" in "/".join(parts).lower() for parts in ole.listdir())
        metadata = ole.get_metadata()
        assert metadata.author == b"Synthetic fixture generator"
        assert metadata.last_saved_by in (None, b"", b"Synthetic fixture generator")
        assert not metadata.company and not metadata.manager


def test_vendor_errors_are_reported_without_the_original_message():
    from tests.compatibility.knowledge.conftest import safe_probe

    with pytest.raises(pytest.fail.Exception) as failure, safe_probe("synthetic provider"):
        raise ValueError("private-provider-response-sentinel")
    assert "private-provider-response-sentinel" not in str(failure.value)
    assert "private-provider-response-sentinel" not in "".join(
        traceback.format_exception(failure.value)
    )


def test_live_failure_report_does_not_publish_vendor_output(tmp_path):
    source = tmp_path / "test_synthetic_reporting.py"
    source.write_text(
        "import logging, os, warnings, pytest\n"
        "from tests.compatibility.knowledge.conftest import safe_probe\n"
        "@pytest.mark.provider_live\n"
        "def test_private_failure():\n"
        "    __tracebackhide__ = True\n"
        "    with safe_probe('synthetic provider'):\n"
        "        os.write(2, b'private-output-sentinel')\n"
        "        logging.warning('private-output-sentinel')\n"
        "        warnings.warn('private-output-sentinel')\n"
        "        raise ValueError('private-output-sentinel')\n",
        encoding="utf-8",
    )
    report = tmp_path / "probe.xml"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "tests.compatibility.knowledge.conftest",
            f"--rootdir={tmp_path}",
            f"--confcutdir={tmp_path}",
            "-c",
            "pyproject.toml",
            str(source),
            "-q",
            f"--junitxml={report}",
            "-o",
            "junit_logging=all",
        ],
        cwd=Path(__file__).parents[3],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    output = result.stdout + result.stderr + report.read_text(encoding="utf-8")
    assert "synthetic provider contract failed" in output
    assert "private-output-sentinel" not in output


def test_mineru_poll_uses_batch_data_identity_during_upload(monkeypatch):
    monkeypatch.setenv("RUN_KNOWLEDGE_PROVIDER_LIVE", "1")
    probe = runpy.run_path(str(Path(__file__).with_name("test_mineru_contract.py")))
    monkeypatch.setattr(probe["time"], "sleep", lambda _: None)

    class UploadThenDone:
        def __init__(self):
            self.results = iter(
                [
                    {"data_id": "synthetic-data", "state": "waiting-file"},
                    {"data_id": "synthetic-data", "state": "done"},
                ]
            )

        def submit(self, source, *, model, pages):
            assert (source, model, pages) == ("synthetic.pdf", "vlm", None)
            return "synthetic-batch", "synthetic-data"

        def batch_result(self, batch, data_id):
            assert (batch, data_id) == ("synthetic-batch", "synthetic-data")
            return next(self.results)

    result = probe["poll_result"](UploadThenDone(), "synthetic.pdf")
    assert result == {"state": "done", "data_id": "synthetic-data"}


def test_html_archive_preserves_official_markdown_and_html_without_inventing_blocks(
    monkeypatch, tmp_path
):
    import io
    from zipfile import ZipFile

    monkeypatch.setenv("RUN_KNOWLEDGE_PROVIDER_LIVE", "1")
    probe = runpy.run_path(str(Path(__file__).with_name("test_mineru_contract.py")))
    raw = io.BytesIO()
    with ZipFile(raw, "w") as archive:
        archive.writestr("full.md", "# Synthetic beam")
        archive.writestr("main.html", "<h1>Synthetic beam</h1>")
        archive.writestr("unrecognized.txt", "preserve me")
    markdown, blocks = probe["verify_archive"](
        raw.getvalue(), tmp_path / "extracted", lambda *_: None, model="html"
    )
    assert markdown == "# Synthetic beam" and blocks == []
    assert (tmp_path / "extracted" / "unrecognized.txt").read_text() == "preserve me"
