"""Managed startup accepts only one bounded, exact host-issued envelope."""

from __future__ import annotations

import json
import os
from io import BytesIO
from pathlib import Path

import pytest

from rhino_mcp.build_identity import PROVIDER_BUILD_ID
from rhino_mcp.managed_bootstrap import (
    MAX_STARTUP_BYTES,
    StartupConfigurationError,
    parse_startup_envelope,
    read_startup_envelope,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_ROOT = (PROJECT_ROOT / "contracts").resolve()
PROVIDER_TOKEN = "test-provider-token-0123456789abcdef"
BRIDGE_TOKEN = "test-bridge-token-0123456789abcdef"


def _payload() -> dict[str, object]:
    return {
        "schemaVersion": 1,
        "packageId": "rhino",
        "releaseVersion": "0.1.0",
        "providerBuildId": PROVIDER_BUILD_ID,
        "connectorInstanceId": "ci_0123456789abcdef0123456789abcdef",
        "generation": 1,
        "mcp": {
            "host": "127.0.0.1",
            "port": 49152,
            "path": "/mcp",
            "bearerToken": PROVIDER_TOKEN,
        },
        "bridge": {
            "host": "127.0.0.1",
            "port": 50123,
            "token": BRIDGE_TOKEN,
        },
        "contractRoot": str(CONTRACT_ROOT),
        "requestTimeoutMs": 15000,
    }


def _parse(payload: dict[str, object] | None = None):
    return parse_startup_envelope(
        json.dumps(payload if payload is not None else _payload()).encode("utf-8")
    )


def test_valid_startup_envelope_resolves_exact_managed_identities() -> None:
    envelope = _parse()

    assert envelope.schema_version == 1
    assert envelope.package_id == "rhino"
    assert envelope.release_version == "0.1.0"
    assert envelope.provider_build_id == PROVIDER_BUILD_ID
    assert envelope.connector_instance_id == "ci_0123456789abcdef0123456789abcdef"
    assert envelope.generation == 1
    assert envelope.mcp.host == "127.0.0.1"
    assert envelope.mcp.path == "/mcp"
    assert envelope.contract_root == CONTRACT_ROOT


@pytest.mark.parametrize(
    "path,value",
    [
        (("schemaVersion",), 2),
        (("packageId",), "other"),
        (("releaseVersion",), "0.2.0"),
        (("providerBuildId",), "sha256:" + "0" * 63 + "1"),
        (("connectorInstanceId",), "ci_not-a-connector"),
        (("generation",), 0),
        (("generation",), True),
        (("generation",), 1 << 64),
        (("requestTimeoutMs",), 0),
        (("requestTimeoutMs",), 120001),
    ],
)
def test_invalid_top_level_identity_is_rejected_without_echoing_secrets(
    path: tuple[str, ...], value: object
) -> None:
    payload = _payload()
    cursor = payload
    for key in path[:-1]:
        cursor = cursor[key]  # type: ignore[assignment,index]
    cursor[path[-1]] = value  # type: ignore[index]

    with pytest.raises(StartupConfigurationError) as exc_info:
        _parse(payload)

    assert PROVIDER_TOKEN not in str(exc_info.value)
    assert BRIDGE_TOKEN not in str(exc_info.value)


@pytest.mark.parametrize(
    "key,value",
    [
        ("host", "localhost"),
        ("host", "127.0.0.2"),
        ("host", "::1"),
        ("port", 0),
        ("port", 1023),
        ("port", 65536),
        ("path", "/other"),
        ("bearerToken", "short"),
    ],
)
@pytest.mark.parametrize("section", ["mcp", "bridge"])
def test_listener_configuration_is_strict_loopback_and_bounded(
    section: str, key: str, value: object
) -> None:
    payload = _payload()
    payload[section][key] = value  # type: ignore[index]

    with pytest.raises(StartupConfigurationError):
        _parse(payload)


def test_unknown_fields_and_equal_secrets_are_rejected() -> None:
    payload = _payload()
    payload["unexpected"] = True
    with pytest.raises(StartupConfigurationError):
        _parse(payload)

    payload = _payload()
    payload["mcp"]["unexpected"] = True  # type: ignore[index]
    with pytest.raises(StartupConfigurationError):
        _parse(payload)

    payload = _payload()
    payload["bridge"]["token"] = PROVIDER_TOKEN  # type: ignore[index]
    with pytest.raises(StartupConfigurationError):
        _parse(payload)


def test_contract_root_must_be_existing_absolute_and_canonical() -> None:
    payload = _payload()
    payload["contractRoot"] = str(CONTRACT_ROOT / "missing")
    with pytest.raises(StartupConfigurationError):
        _parse(payload)

    payload = _payload()
    payload["contractRoot"] = (
        os.fspath(CONTRACT_ROOT.parent) + os.sep + "." + os.sep + "contracts"
    )
    with pytest.raises(StartupConfigurationError):
        _parse(payload)


def test_duplicate_members_non_json_constants_and_invalid_utf8_are_rejected() -> None:
    valid = json.dumps(_payload(), separators=(",", ":"))
    duplicate = valid.replace(
        '"schemaVersion":1', '"schemaVersion":1,"schemaVersion":1'
    )

    for raw in (
        duplicate.encode("utf-8"),
        valid.replace('"schemaVersion":1', '"schemaVersion":NaN').encode("utf-8"),
        b"\xff",
    ):
        with pytest.raises(StartupConfigurationError):
            parse_startup_envelope(raw)


def test_stdin_is_bounded_and_requires_one_complete_json_document() -> None:
    encoded = json.dumps(_payload()).encode("utf-8")
    exact_limit = encoded + b" " * (MAX_STARTUP_BYTES - len(encoded))
    assert read_startup_envelope(BytesIO(exact_limit)).generation == 1

    with pytest.raises(StartupConfigurationError):
        read_startup_envelope(BytesIO(exact_limit + b" "))

    with pytest.raises(StartupConfigurationError):
        read_startup_envelope(BytesIO(b"{} {}"))
