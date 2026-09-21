"""A lost post-dispatch response is never replayed by the Provider."""

from __future__ import annotations

import time

import pytest

from rhino_mcp.bridge import BridgeClient, BridgeResultUnknown
from tests.fixtures.bridge_contract import FakeBridge, bridge_config


def test_read_only_command_with_lost_response_is_result_unknown_and_not_retried() -> (
    None
):
    with FakeBridge(close_after_command=True) as fake:
        client = BridgeClient(bridge_config(fake.endpoint))

        with pytest.raises(BridgeResultUnknown) as caught:
            client.call("get_document_summary", {})

        time.sleep(0.05)
        assert caught.value.category == "resultUnknown"
        assert len(fake.command_frames) == 1
        assert fake.command_frames[0]["type"] == "get_document_summary"
        assert fake.connection_count == 1
