"""Opt-in unsigned candidates: installed runtimes with no source tree in their cwd.

These tests do not authorize publisher trust or engineering execution. RFEM runs
in metadata mode without business credentials or an RFEM SDK connection.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from app.agent.plugin_runtime.discovery import discover_connector
from tests.integration.test_rhino_release_process import (
    _descriptor,
    _extract_artifact,
    _start_provider,
    _stop_process,
)


@pytest.mark.asyncio
@pytest.mark.parametrize("package,expected_tools", [("rhino", 70), ("dlubal-rfem", 8)])
async def test_installed_artifact_metadata_uses_generic_typed_contract_without_sources(
    tmp_path: Path, package: str, expected_tools: int
) -> None:
    prefix = "RHINO" if package == "rhino" else "RFEM"
    archive = os.environ.get(prefix + "_RELEASE_ARCHIVE")
    receipt = os.environ.get(prefix + "_RELEASE_TEST_RECEIPT")
    if not archive and not receipt:
        pytest.skip("Explicit archive and unsigned test receipt are required.")
    assert archive and receipt, (
        "Candidate archive and receipt must be supplied together."
    )
    stage = tmp_path / "installed"
    stage.mkdir()
    release = _extract_artifact(Path(archive), Path(receipt), stage)
    assert release["packageId"] == package
    assert not (stage / "apps").exists()
    assert not (stage / "plugins").exists()
    process = None
    try:
        process, port = _start_provider(
            stage,
            release,
            generation=1,
            provider_token="metadata_" + "m" * 40,
            mode="metadata",
        )
        descriptor = _descriptor(
            release,
            generation=1,
            provider_port=port,
            provider_token="metadata_" + "m" * 40,
            connection_state="storedUnverified",
        )
        async with discover_connector(
            descriptor, expected_digest=release["toolCatalogDigest"]
        ) as discovered:
            assert len(discovered.catalog.tools) == expected_tools
            assert discovered.digest == release["toolCatalogDigest"]
            assert {
                entry.native_tool_name
                for entry in discovered.catalog.tools_by_adapter_name.values()
            } == {
                tool["name"]
                for tool in json.loads((stage / "tool-preview.json").read_bytes())[
                    "tools"
                ]
            }
            assert all(
                entry.plugin_identity == descriptor.identity
                for entry in discovered.catalog.tools_by_adapter_name.values()
            )
    finally:
        if process is not None:
            _stop_process(process)
