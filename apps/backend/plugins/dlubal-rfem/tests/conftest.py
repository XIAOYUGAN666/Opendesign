import pytest

from dlubal_rfem_mcp.core.identity import provider_build_id


@pytest.fixture
def envelope(tmp_path):
    return {
        "schemaVersion": 1,
        "connectorInstanceId": "ci_" + "1" * 32,
        "generation": 1,
        "bind": {"host": "127.0.0.1", "port": 8765, "path": "/mcp"},
        "bearerToken": "test_bearer_" + "b" * 40,
        "credential": {
            "fieldId": "dlubal-api-key",
            "revision": 1,
            "value": "fixture-manual",
        },
        "data": {"executionDatabase": str(tmp_path / "executions.sqlite3")},
        "software": {"safeIdentity": "si_" + "2" * 32, "build": "6.14.0013.249"},
        "providerBuildId": provider_build_id(),
    }
