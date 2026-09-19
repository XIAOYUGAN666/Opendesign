"""Tauri-owned, bounded startup for the Rhino Streamable HTTP Provider."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any, BinaryIO, Literal, NoReturn

import uvicorn
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    SecretStr,
    ValidationError,
)
from pydantic import field_validator, model_validator

from rhino_mcp.bridge import (
    BridgeClient,
    BridgeConfig,
    BridgeRejected,
    BridgeUnavailable,
)
from rhino_mcp.build_identity import PROVIDER_BUILD_ID, RELEASE_VERSION
from rhino_mcp.server import (
    ManagedTokenVerifier,
    create_authenticated_http_app,
    create_mcp_server,
)
from rhino_mcp.validation import validate_contract_inventory

MAX_STARTUP_BYTES = 65_536
_MAX_U64 = (1 << 64) - 1
_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{32,256}\Z")


class StartupConfigurationError(ValueError):
    """Safe, non-sensitive rejection of the managed startup contract."""

    category = "invalidStartup"

    def __init__(self) -> None:
        super().__init__("Managed Provider startup configuration was rejected.")


class _McpEndpoint(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    host: Literal["127.0.0.1"]
    port: int = Field(strict=True, ge=1024, le=65535)
    path: Literal["/mcp"]
    bearer_token: SecretStr = Field(alias="bearerToken")

    @field_validator("bearer_token")
    @classmethod
    def _validate_bearer_token(cls, value: SecretStr) -> SecretStr:
        if not _TOKEN_PATTERN.fullmatch(value.get_secret_value()):
            raise ValueError("Invalid bearer token.")
        return value


class _BridgeStartup(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    host: Literal["127.0.0.1"]
    port: int = Field(strict=True, ge=1024, le=65535)
    token: SecretStr

    @field_validator("token")
    @classmethod
    def _validate_bridge_token(cls, value: SecretStr) -> SecretStr:
        if not _TOKEN_PATTERN.fullmatch(value.get_secret_value()):
            raise ValueError("Invalid Bridge token.")
        return value


class StartupEnvelope(BaseModel):
    """Exact data contract written once by the trusted native host."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = Field(alias="schemaVersion")
    package_id: Literal["rhino"] = Field(alias="packageId")
    release_version: str = Field(alias="releaseVersion")
    provider_build_id: str = Field(
        alias="providerBuildId",
        pattern=r"^sha256:[0-9a-f]{64}$",
    )
    connector_instance_id: str = Field(
        alias="connectorInstanceId",
        pattern=r"^ci_[0-9a-f]{32}$",
    )
    generation: int = Field(strict=True, ge=1, le=_MAX_U64)
    mcp: _McpEndpoint
    bridge: _BridgeStartup
    contract_root: Path = Field(alias="contractRoot")
    request_timeout_ms: int = Field(
        alias="requestTimeoutMs",
        strict=True,
        ge=100,
        le=120_000,
    )
    _contract_digest: str = PrivateAttr(default="")

    @model_validator(mode="after")
    def _validate_fixed_identity_and_separation(self) -> StartupEnvelope:
        if self.release_version != RELEASE_VERSION:
            raise ValueError("Release identity mismatch.")
        if self.provider_build_id != PROVIDER_BUILD_ID:
            raise ValueError("Provider build identity mismatch.")
        if hmac.compare_digest(
            self.mcp.bearer_token.get_secret_value(),
            self.bridge.token.get_secret_value(),
        ):
            raise ValueError("Credential domains must be distinct.")
        if self.mcp.port == self.bridge.port:
            raise ValueError("Listener endpoints must be distinct.")
        return self

    @property
    def contract_digest(self) -> str:
        return self._contract_digest


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, member in pairs:
        if key in value:
            raise ValueError("Duplicate JSON member.")
        value[key] = member
    return value


def _reject_constant(_value: str) -> NoReturn:
    raise ValueError("Non-JSON numeric constant.")


def _validated_contract_root(raw_root: Any) -> tuple[Path, str]:
    if not isinstance(raw_root, str) or not raw_root:
        raise StartupConfigurationError()
    try:
        if raw_root != os.path.normpath(raw_root):
            raise StartupConfigurationError()
        root = Path(raw_root)
        if not root.is_absolute():
            raise StartupConfigurationError()
        canonical_root = root.resolve(strict=True)
        if not canonical_root.is_dir() or str(canonical_root) != raw_root:
            raise StartupConfigurationError()
        validate_contract_inventory(canonical_root)
        protocol_path = (canonical_root / "protocol.json").resolve(strict=True)
        protocol_path.relative_to(canonical_root)
        if not protocol_path.is_file():
            raise StartupConfigurationError()
        contract_digest = (
            "sha256:" + hashlib.sha256(protocol_path.read_bytes()).hexdigest()
        )
    except StartupConfigurationError:
        raise
    except Exception:
        raise StartupConfigurationError() from None
    return canonical_root, contract_digest


def parse_startup_envelope(payload: bytes) -> StartupEnvelope:
    """Parse and validate one strict UTF-8 JSON startup document."""
    if not isinstance(payload, bytes) or not 0 < len(payload) <= MAX_STARTUP_BYTES:
        raise StartupConfigurationError()
    try:
        decoded = payload.decode("utf-8", errors="strict")
        value = json.loads(
            decoded,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
        if not isinstance(value, dict):
            raise ValueError("Startup input must be a JSON object.")
        root, digest = _validated_contract_root(value.get("contractRoot"))
        value["contractRoot"] = str(root)
        envelope = StartupEnvelope.model_validate(value)
        object.__setattr__(envelope, "contract_root", root)
        object.__setattr__(envelope, "_contract_digest", digest)
    except StartupConfigurationError:
        raise
    except (
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValidationError,
        TypeError,
        ValueError,
    ):
        raise StartupConfigurationError() from None
    return envelope


def read_startup_envelope(stream: BinaryIO) -> StartupEnvelope:
    """Read at most 64 KiB plus one sentinel byte from the closed stdin pipe."""
    try:
        payload = stream.read(MAX_STARTUP_BYTES + 1)
    except Exception:
        raise StartupConfigurationError() from None
    if not isinstance(payload, bytes) or len(payload) > MAX_STARTUP_BYTES:
        raise StartupConfigurationError()
    return parse_startup_envelope(payload)


def _ready_record(envelope: StartupEnvelope) -> dict[str, Any]:
    return {
        "schemaVersion": 1,
        "kind": "ready",
        "packageId": "rhino",
        "connectorInstanceId": envelope.connector_instance_id,
        "generation": envelope.generation,
        "providerBuildId": envelope.provider_build_id,
        "port": envelope.mcp.port,
    }


async def _serve(envelope: StartupEnvelope) -> None:
    bridge_client = BridgeClient(
        BridgeConfig(
            endpoint=(envelope.bridge.host, envelope.bridge.port),
            timeout_seconds=envelope.request_timeout_ms / 1000,
            generation=envelope.generation,
            token=envelope.bridge.token.get_secret_value(),
            provider_build_id=envelope.provider_build_id,
            contract_digest=envelope.contract_digest,
            contract_root=envelope.contract_root,
        )
    )
    token_verifier = ManagedTokenVerifier(
        envelope.mcp.bearer_token.get_secret_value(),
        client_id=envelope.connector_instance_id,
    )
    app = create_authenticated_http_app(
        create_mcp_server(bridge_client),
        token_verifier=token_verifier,
        port=envelope.mcp.port,
    )
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host=envelope.mcp.host,
            port=envelope.mcp.port,
            log_config=None,
            access_log=False,
            log_level="critical",
            proxy_headers=False,
            forwarded_allow_ips="",
            lifespan="on",
        )
    )
    server_task = asyncio.create_task(server.serve())
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 15.0
    try:
        while not server.started:
            if server_task.done():
                await server_task
                raise StartupConfigurationError()
            if loop.time() >= deadline:
                raise StartupConfigurationError()
            await asyncio.sleep(0.01)

        sys.stdout.write(
            json.dumps(_ready_record(envelope), separators=(",", ":")) + "\n"
        )
        sys.stdout.flush()
        await server_task
    finally:
        if not server_task.done():
            server.should_exit = True
            try:
                await asyncio.wait_for(server_task, timeout=10)
            except Exception:
                pass
        token_verifier.clear()


def _write_error(category: str) -> None:
    sys.stderr.write(
        json.dumps(
            {"schemaVersion": 1, "kind": "error", "category": category},
            separators=(",", ":"),
        )
        + "\n"
    )
    sys.stderr.flush()


def main() -> int:
    """Run only as a Tauri-launched module with one stdin startup document."""
    logging.disable(logging.CRITICAL)
    if len(sys.argv) != 1:
        _write_error("invalidStartup")
        return 2
    try:
        envelope = read_startup_envelope(sys.stdin.buffer)
        asyncio.run(_serve(envelope))
    except KeyboardInterrupt:
        # Match Uvicorn's CLI runner: Server.serve() restores and re-raises
        # captured signals after its graceful shutdown has completed.
        return 0
    except StartupConfigurationError:
        _write_error("invalidStartup")
        return 2
    except BridgeRejected:
        _write_error("bridgeRejected")
        return 3
    except BridgeUnavailable:
        _write_error("bridgeUnavailable")
        return 4
    except Exception:
        _write_error("startupFailed")
        return 5
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
