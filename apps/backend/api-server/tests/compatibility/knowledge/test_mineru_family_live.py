"""Synthetic per-family MinerU capability probes through the owning client."""

import asyncio
import hashlib
import json
import os
import re
import zipfile
from pathlib import Path
from uuid import uuid4

import pytest
from dotenv import dotenv_values
from pydantic import SecretStr

from src.modules.knowledge.integrations.mineru import MinerUClient, MinerUState, SourceSegmentInput
from tests.compatibility.knowledge.fixtures import make_format
from tests.compatibility.knowledge.mineru_html_checkpoint import submit_or_resume

pytestmark = [
    pytest.mark.compatibility,
    pytest.mark.provider_live,
    pytest.mark.skipif(os.getenv("RUN_KNOWLEDGE_LIVE") != "1", reason="live provider is opt-in"),
]


@pytest.mark.parametrize(
    "extension,generator",
    [
        (".pdf", "pdf"),
        (".png", "image"),
        (".docx", "docx"),
        (".pptx", "pptx"),
        (".xlsx", "xlsx"),
        (".html", "html"),
    ],
)
async def test_mineru_family(extension, generator, tmp_path, record_property):
    __tracebackhide__ = True
    config = dotenv_values(".env")
    token = os.getenv("MINERU_TOKEN") or config.get("MINERU_TOKEN")
    assert token, "MinerU configuration unavailable"
    source = make_format({"extension": extension, "generator": generator}, tmp_path)
    if generator == "pptx":
        from pptx import Presentation

        presentation = Presentation(source)
        presentation.slides[0].notes_slide.notes_text_frame.text = "Synthetic speaker note"
        presentation.save(source)
    elif generator == "xlsx":
        from openpyxl import load_workbook

        workbook = load_workbook(source)
        workbook.active["D2"] = "=B2*C2*100"
        workbook.save(source)
        # Give the synthetic formula a stored numeric cache without evaluating it.
        with zipfile.ZipFile(source) as archive:
            members = {name: archive.read(name) for name in archive.namelist()}
        sheet = members["xl/worksheets/sheet1.xml"].decode("utf-8")
        sheet, count = re.subn(
            r'(<c r="D2"[^>]*><f>B2\*C2\*100</f><v>)(?:</v>)',
            r"\g<1>6000</v>",
            sheet,
        )
        assert count == 1
        members["xl/worksheets/sheet1.xml"] = sheet.encode("utf-8")
        with zipfile.ZipFile(source, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in members.items():
                archive.writestr(name, data)
    elif generator == "docx":
        from docx import Document

        document = Document(source)
        document.add_paragraph("Synthetic equation: M = F L / 4")
        document.save(source)
    client = MinerUClient(SecretStr(token))
    try:
        scratch = (
            Path(__file__).resolve().parents[6]
            / ".superpowers/sdd/2026-11-06-knowledge-context-rebuild"
        )
        if generator == "html":
            submission = await submit_or_resume(
                client,
                source,
                hashlib.sha256(source.read_bytes()).hexdigest(),
                scratch / "task-1-html-checkpoint.json",
            )
        else:
            submission = await client.submit_file(SourceSegmentInput(source, uuid4().hex, "vlm"))
        poll_count = 0
        async with asyncio.timeout(600):
            while True:
                try:
                    status = await client.poll(submission)
                except Exception as error:
                    if generator == "html":
                        (scratch / "task-1-html-status.json").write_text(
                            json.dumps(
                                {
                                    "phase": "error",
                                    "poll_count": poll_count,
                                    "category": getattr(
                                        getattr(error, "category", None), "value", "unavailable"
                                    ),
                                }
                            ),
                            encoding="utf-8",
                        )
                    raise
                poll_count += 1
                if generator == "html":
                    (scratch / "task-1-html-status.json").write_text(
                        json.dumps(
                            {
                                "phase": status.state.value,
                                "poll_count": poll_count,
                                "progress": status.progress,
                            }
                        ),
                        encoding="utf-8",
                    )
                if status.state is MinerUState.SUCCEEDED:
                    break
                await asyncio.sleep(2)
        artifact = await client.save_all(submission, tmp_path / "artifact")
        with zipfile.ZipFile(artifact.raw_archive) as archive:
            names = archive.namelist()
            assert any(name.endswith("full.md") for name in names)
            content_names = [name for name in names if name.endswith("_content_list.json")]
            record_property("content_list", bool(content_names))
            if generator != "html":
                assert len(content_names) == 1
            record_property("html", any(name.endswith("main.html") for name in names))
            record_property("image_assets", sum("images/" in name for name in names))
            selected = [name for name in names if name.endswith((".json", ".md", ".html"))]
            output = "\n".join(
                archive.read(name).decode("utf-8", errors="replace") for name in selected
            )
            record_property("speaker_note_text", "Synthetic speaker note" in output)
            record_property("formula_text", "B2*C2*100" in output or "B2 * C2 * 100" in output)
            record_property("cached_value_text", "6000" in output)
            if content_names:
                blocks = json.loads(archive.read(content_names[0]))
                assert isinstance(blocks, list) and blocks
                assert all(isinstance(block, dict) for block in blocks)
                keys = {key for block in blocks if isinstance(block, dict) for key in block}
                for key in (
                    "page_idx",
                    "bbox",
                    "img_path",
                    "text",
                    "table_body",
                    "formula",
                    "notes",
                    "cells",
                ):
                    record_property("field_" + key, key in keys)
    finally:
        await client.close()
