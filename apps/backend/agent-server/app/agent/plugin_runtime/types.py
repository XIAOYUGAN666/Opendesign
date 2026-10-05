from __future__ import annotations

import re
from typing import Annotated, Literal
from uuid import UUID

from mcp.types import Tool as MCPTool
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

ConnectorId = Annotated[str, Field(pattern=r"^ci_[0-9a-f]{32}$")]
Digest = Annotated[str, Field(pattern=r"^sha256:[0-9a-f]{64}$")]
Revision = Annotated[int, Field(strict=True, ge=1, le=9007199254740991)]
NativeToolName = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,128}$")]


class ExactModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, hide_input_in_errors=True
    )


class ConnectorDescriptorV1(ExactModel):
    connectorInstanceId: ConnectorId
    packageId: Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")]
    pluginVersion: Annotated[
        str, Field(pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
    ]
    artifactVariantId: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,127}$")]
    providerBuildId: Digest
    generation: Revision
    url: str = Field(repr=False)
    bearerToken: SecretStr = Field(exclude=True, repr=False)
    toolCatalogDigest: Digest
    softwareIdentity: Annotated[str, Field(pattern=r"^si_[0-9a-f]{32}$")]

    @field_validator("url")
    @classmethod
    def endpoint(cls, value: str) -> str:
        match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{3,4})/mcp", value)
        if not match or not 1024 <= int(match[1]) <= 65535:
            raise ValueError("invalidConnectorEndpoint")
        return value

    @field_validator("bearerToken")
    @classmethod
    def token(cls, value: SecretStr) -> SecretStr:
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,512}", value.get_secret_value()):
            raise ValueError("invalidConnectorCredential")
        return value


class HostRevisionV1(ExactModel):
    schemaVersion: Literal[1]
    hostGeneration: str
    revision: Revision

    @field_validator("schemaVersion", mode="before")
    @classmethod
    def exact_one(cls, value: object) -> object:
        if type(value) is not int or value != 1:
            raise ValueError("invalidContractVersion")
        return value

    @field_validator("hostGeneration")
    @classmethod
    def host_id(cls, value: str) -> str:
        if str(UUID(value)) != value:
            raise ValueError("invalidHostGeneration")
        return value


class HostSnapshotV1(HostRevisionV1):
    leaseTtlSeconds: Literal[30]
    connectors: list[ConnectorDescriptorV1] = Field(max_length=64)

    @model_validator(mode="after")
    def unique_connectors(self):
        identities = [item.connectorInstanceId for item in self.connectors]
        if len(set(identities)) != len(identities):
            raise ValueError("duplicateConnector")
        endpoints = [item.url for item in self.connectors]
        if len(set(endpoints)) != len(endpoints):
            raise ValueError("duplicateEndpoint")
        return self


class ExpectedConnectorV1(ExactModel):
    expectedGeneration: Revision
    expectedRevision: Revision


class ToolPreferenceV1(ExactModel):
    nativeToolName: NativeToolName
    enabled: bool
    approval: Literal["ask", "always_allow", "block"]


class ToolPreferencesUpdateV1(ExpectedConnectorV1):
    tools: list[ToolPreferenceV1] = Field(max_length=1024)

    @model_validator(mode="after")
    def unique_tools(self):
        if len({item.nativeToolName for item in self.tools}) != len(self.tools):
            raise ValueError("duplicateToolPreference")
        return self


class RFEMDiagnosticV1(ExpectedConnectorV1):
    kind: Literal["health", "applicationInfo"]


class ConnectorStatusV1(ExactModel):
    connectorInstanceId: ConnectorId
    generation: Revision
    status: Annotated[str, Field(pattern=r"^[A-Za-z]{1,64}$")]
    inFlight: Annotated[int, Field(ge=0)]


class RegistryStatusV1(ExactModel):
    schemaVersion: Literal[1] = 1
    hostGeneration: str | None
    revision: Annotated[int, Field(ge=0)]
    leaseActive: bool
    connectors: list[ConnectorStatusV1]


class PluginToolView(MCPTool):
    nativeToolName: NativeToolName
    adapterToolName: str
    risk: Literal["read_only", "write", "destructive", "unknown"]
    enabled: bool
    approval: Literal["ask", "always_allow", "block"]


class PluginToolsV1(ExactModel):
    schemaVersion: Literal[1] = 1
    connectorInstanceId: ConnectorId
    generation: Revision
    revision: Revision
    toolCatalogDigest: Digest
    tools: list[PluginToolView]


class PreferenceResponseV1(ExactModel):
    schemaVersion: Literal[1] = 1
    connectorInstanceId: ConnectorId
    generation: Revision
    revision: Revision
    tools: list[ToolPreferenceV1]


class DiagnosticResponseV1(ExactModel):
    schemaVersion: Literal[1] = 1
    kind: Literal["mcp", "health", "applicationInfo"]
    status: Literal["ready", "connected"]
    toolCatalogDigest: Digest | None = None


class DrainResponseV1(ExactModel):
    schemaVersion: Literal[1] = 1
    inFlight: Annotated[int, Field(ge=0)]
    status: Literal["draining"]
