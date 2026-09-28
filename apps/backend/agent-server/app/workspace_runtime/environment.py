from __future__ import annotations

import os
from collections.abc import Mapping
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, SecretStr, ValidationError, field_validator


class WorkspaceRuntimeConfigurationError(RuntimeError):
    category = "WORKSPACE_RUNTIME_CONFIGURATION_INVALID"

    def __init__(self) -> None:
        super().__init__(self.category)


def canonical_loopback_url(value: str) -> str | None:
    parsed = urlsplit(value.strip())
    if (
        parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        return None
    try:
        port = parsed.port
    except ValueError:
        return None
    if port is None or port <= 0 or port > 65535:
        return None
    return f"http://127.0.0.1:{port}"


class ApiServerEnvironment(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    api_server_url: str
    api_server_agent_token: SecretStr

    @field_validator("api_server_url")
    @classmethod
    def validate_api_server_url(cls, value: str) -> str:
        canonical = canonical_loopback_url(value)
        if canonical is None:
            raise ValueError("a canonical loopback HTTP URL is required")
        return canonical

    @field_validator("api_server_agent_token")
    @classmethod
    def validate_api_server_secret(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("a non-empty credential is required")
        return value


class WorkspaceControlEnvironment(ApiServerEnvironment):
    agent_server_url: str
    agent_server_runtime_token: SecretStr

    @field_validator("agent_server_url")
    @classmethod
    def validate_loopback_url(cls, value: str) -> str:
        canonical = canonical_loopback_url(value)
        if canonical is None:
            raise ValueError("a canonical loopback HTTP URL is required")
        return canonical

    @field_validator(
        "agent_server_runtime_token",
    )
    @classmethod
    def validate_nonempty_secret(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("a non-empty credential is required")
        return value


class WorkspaceRuntimeEnvironment(WorkspaceControlEnvironment):
    e2b_api_key: SecretStr

    @field_validator("e2b_api_key")
    @classmethod
    def validate_e2b_secret(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("a non-empty credential is required")
        return value


class PermissionProfileControlEnvironment(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    agent_server_url: str
    agent_server_runtime_token: SecretStr

    @field_validator("agent_server_url")
    @classmethod
    def validate_loopback_url(cls, value: str) -> str:
        canonical = canonical_loopback_url(value)
        if canonical is None:
            raise ValueError("a canonical loopback HTTP URL is required")
        return canonical

    @field_validator("agent_server_runtime_token")
    @classmethod
    def validate_runtime_secret(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("a non-empty credential is required")
        return value


def load_workspace_runtime_environment(
    environment: Mapping[str, str],
) -> WorkspaceRuntimeEnvironment:
    try:
        return WorkspaceRuntimeEnvironment.model_validate(
            {
                "api_server_url": environment.get("API_SERVER_URL", ""),
                "api_server_agent_token": environment.get("API_SERVER_AGENT_TOKEN", ""),
                "agent_server_url": environment.get("AGENT_SERVER_URL", ""),
                "agent_server_runtime_token": environment.get(
                    "AGENT_SERVER_RUNTIME_TOKEN", ""
                ),
                "e2b_api_key": environment.get("E2B_API_KEY", ""),
            }
        )
    except ValidationError as error:
        raise WorkspaceRuntimeConfigurationError() from error


def load_workspace_control_environment(
    environment: Mapping[str, str],
) -> WorkspaceControlEnvironment:
    """Load the loopback control-plane contract without requiring E2B.

    Startup reconciliation must still classify durable state when execution is
    not configured.  Provider access remains separately fail-closed.
    """

    try:
        return WorkspaceControlEnvironment.model_validate(
            {
                "api_server_url": environment.get("API_SERVER_URL", ""),
                "api_server_agent_token": environment.get("API_SERVER_AGENT_TOKEN", ""),
                "agent_server_url": environment.get("AGENT_SERVER_URL", ""),
                "agent_server_runtime_token": environment.get(
                    "AGENT_SERVER_RUNTIME_TOKEN", ""
                ),
            }
        )
    except ValidationError as error:
        raise WorkspaceRuntimeConfigurationError() from error


def load_permission_profile_control_environment(
    environment: Mapping[str, str] | None = None,
) -> PermissionProfileControlEnvironment:
    source = environment if environment is not None else os.environ
    try:
        return PermissionProfileControlEnvironment.model_validate(
            {
                "agent_server_url": source.get("AGENT_SERVER_URL", ""),
                "agent_server_runtime_token": source.get(
                    "AGENT_SERVER_RUNTIME_TOKEN", ""
                ),
            }
        )
    except ValidationError as error:
        raise WorkspaceRuntimeConfigurationError() from error


def load_api_server_environment(environment: Mapping[str, str]) -> ApiServerEnvironment:
    """Load only the credentials that safe control routes need.

    UI recovery/export routes must remain available even when an E2B credential
    has not been configured; they only proxy bounded API-owned state.
    """

    try:
        return ApiServerEnvironment.model_validate(
            {
                "api_server_url": environment.get("API_SERVER_URL", ""),
                "api_server_agent_token": environment.get("API_SERVER_AGENT_TOKEN", ""),
            }
        )
    except ValidationError as error:
        raise WorkspaceRuntimeConfigurationError() from error
