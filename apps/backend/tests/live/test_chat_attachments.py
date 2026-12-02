"""Opt-in provider evidence using only synthetic media and task-owned sandbox."""
import asyncio
import base64
import os
import struct
import zlib
from pathlib import Path

import pytest
from langchain_core.messages import HumanMessage

from src.agent.attachments.model_capabilities import model_capabilities
from src.agent.models.environment import load_model_environment
from src.agent.models.factory import create_model

pytestmark = pytest.mark.skipif(os.getenv("RUN_CHAT_ATTACHMENTS_LIVE") != "1", reason="Opt in to synthetic live model attachment probes")


def blue_png():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress((b"\x00" + b"\x10\x30\xf0" * 64) * 64)) + chunk(b"IEND", b"")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model_id", ["openai:gpt-6-luna", "openai:gpt-6.1-terra"]
)
async def test_selected_openai_model_reads_standard_image(model_id):
    model = create_model(model_id, load_model_environment())
    assert model_capabilities(model).images, "Official profile does not establish image capability"
    async with asyncio.timeout(90):
        response = await model.ainvoke([HumanMessage(content=[
            {"type": "text", "text": "Name the dominant color in this image. Answer with one English color word."},
            {"type": "image", "base64": base64.b64encode(blue_png()).decode(), "mime_type": "image/png"},
        ])])
    assert "blue" in response.text.lower()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model_id", ["openai:gpt-6-luna", "openai:gpt-6.1-terra"]
)
async def test_selected_openai_model_reads_standard_pdf(model_id):
    model = create_model(model_id, load_model_environment())
    assert model_capabilities(model).pdf
    data = (Path(__file__).parents[1] / "fixtures/attachment-synthetic.pdf").read_bytes()
    async with asyncio.timeout(90):
        response = await model.ainvoke([HumanMessage(content=[
            {"type": "text", "text": "What is the verification value in the attached PDF? Return only the number."},
            {"type": "file", "base64": base64.b64encode(data).decode(), "mime_type": "application/pdf", "filename": "synthetic.pdf"},
        ])])
    assert "731" in response.text
