"""Opt-in provider evidence using only synthetic media and task-owned sandbox."""
import asyncio
import base64
import hashlib
import os
import struct
import zlib
from uuid import uuid4
from pathlib import Path

import pytest
from e2b import AsyncSandbox
from langchain_e2b import AsyncE2BSandbox
from langchain_core.messages import HumanMessage
from app.agent.params.model.factory import create_model
from app.agent.params.model.environment import load_model_environment
from app.attachments.model_capabilities import model_capabilities

pytestmark = pytest.mark.skipif(os.getenv("RUN_CHAT_ATTACHMENTS_LIVE") != "1", reason="Opt in to synthetic model/E2B attachment probes")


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


@pytest.mark.asyncio
async def test_e2b_original_input_round_trip_outside_workspace():
    if not os.getenv("E2B_API_KEY"):
        pytest.fail("E2B credential missing for explicitly requested live probe")
    sandbox = await AsyncSandbox.create(timeout=180, secure=True, allow_internet_access=False, envs={}, metadata={"owner": "attachment-verification", "run_id": str(uuid4())})
    try:
        backend = AsyncE2BSandbox(sandbox=sandbox, workdir="/home/user")
        payload = b"\x00\xff synthetic attachment original\r\n"
        path = f"/attachments/{uuid4()}/original/input.bin"
        results = await backend.aupload_files([(path, payload)])
        assert results[0].error is None
        assert (await backend.adownload_files([path]))[0].content == payload
        response = await backend.aexecute(f"python -c \"import hashlib; print(hashlib.sha256(open('{path}','rb').read()).hexdigest())\"", timeout=20)
        assert response.exit_code == 0 and hashlib.sha256(payload).hexdigest() in response.output
    finally:
        await asyncio.wait_for(asyncio.shield(sandbox.kill()), 30)
        assert not await sandbox.is_running()
