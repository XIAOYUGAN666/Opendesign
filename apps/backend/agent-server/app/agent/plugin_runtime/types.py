from __future__ import annotations

import re
import json
from dataclasses import dataclass, field as dataclass_field
from typing import Annotated, ClassVar, Literal
from uuid import UUID

from mcp.types import Tool as MCPTool
from jsonschema_rs import validator_for
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
    model_validator,
    ValidationInfo,
)
from app.agent.plugin_runtime.host_contract_generated import (
    PluginConfigurationV1,
    SecretSlotStatusV1,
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


# New declarations are independently generated; active V1 handlers retain their
# existing models until the corresponding owner implements the new operations.
SOURCE_IDENTITY = "github:XIAOYUGAN666/opendesign-plugins"
PackageId = Annotated[
    str, Field(pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$", max_length=64)
]
OperationId = Annotated[
    str,
    Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"),
]
SafeReference = Annotated[str, Field(min_length=1, max_length=256)]
PluginVersion = Annotated[
    str, Field(pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
]
SafeRevision = Annotated[int, Field(strict=True, ge=0, le=9007199254740991)]
ConnectionState = SecretSlotStatusV1.model_fields["status"].annotation


class BoundedControlModel(ExactModel):
    body_limit: ClassVar[int] = 64 * 1024
    model_config = ConfigDict(
        json_schema_extra=lambda schema, model: schema.update(
            {"x-body-limit": model.body_limit}
        )
    )

    @field_validator("schemaVersion", mode="before", check_fields=False)
    @classmethod
    def exact_version(cls, value):
        if type(value) is not int:
            raise ValueError("invalidContractVersion")
        return value

    @classmethod
    def model_validate_json(
        cls,
        json_data,
        *,
        strict=None,
        extra=None,
        context=None,
        by_alias=None,
        by_name=None,
    ):
        size = (
            len(json_data.encode("utf-8"))
            if isinstance(json_data, str)
            else len(json_data)
        )
        if size > cls.body_limit:
            raise ValueError("controlBodyTooLarge")
        return super().model_validate_json(
            json_data,
            strict=strict,
            extra=extra,
            context=context,
            by_alias=by_alias,
            by_name=by_name,
        )


class PluginIdentityV2(ExactModel):
    sourceIdentity: Literal[SOURCE_IDENTITY]
    packageId: PackageId


class PluginResourceReferenceV2(ExactModel):
    identity: PluginIdentityV2
    pluginVersion: PluginVersion
    artifactVariantId: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_.-]{0,127}$")]
    providerBuildId: Digest
    toolCatalogDigest: Digest
    configurationRevision: SafeRevision
    resourceRevision: SafeRevision
    secretRevision: SafeRevision


def _deny_schema_retrieval(_uri):
    raise ValueError("externalSchemaRejected")


def _reject_secret_metadata(value, secret_fields, depth=0):
    if depth > 64:
        raise ValueError("invalidConfiguration")
    if isinstance(value, dict):
        if secret_fields.intersection(value):
            raise ValueError("secretConfigurationRejected")
        for child in value.values():
            _reject_secret_metadata(child, secret_fields, depth + 1)
    elif isinstance(value, list):
        for child in value:
            _reject_secret_metadata(child, secret_fields, depth + 1)


def _validate_configuration_metadata(schema, secret_fields):
    # Host owns schema derivation. Consume its full metadata without interpreting
    # a properties key as a supplied secret value; only that position is exempt.
    if not isinstance(schema, dict):
        # ValueError is the Pydantic validation contract; TypeError escapes it.
        raise ValueError("invalidConfiguration")  # noqa: TRY004
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        raise ValueError("invalidConfiguration")  # noqa: TRY004
    if not secret_fields.issubset(properties):
        raise ValueError("secretConfigurationRejected")
    for field, node in properties.items():
        marker = isinstance(node, dict) and (
            node.get("writeOnly") is True or node.get("format") == "password"
        )
        if marker != (field in secret_fields):
            raise ValueError("secretConfigurationRejected")
        if field in secret_fields and (
            not isinstance(node, dict)
            or node.get("type") != "string"
            or node.get("writeOnly") is not True
            or node.get("format") != "password"
            or set(node).intersection(
                {
                    "default",
                    "example",
                    "examples",
                    "const",
                    "enum",
                    "$ref",
                    "$dynamicRef",
                    "$recursiveRef",
                    "if",
                    "then",
                    "else",
                    "allOf",
                    "anyOf",
                    "oneOf",
                    "not",
                }
            )
        ):
            raise ValueError("secretConfigurationRejected")
        _reject_secret_metadata(node, secret_fields)
    _reject_secret_metadata(
        {key: value for key, value in schema.items() if key != "properties"},
        secret_fields,
    )


class PluginDeclarationV1(MCPTool):
    model_config = ExactModel.model_config
    semanticFingerprint: Digest


class InstalledPluginPublicationV1(PluginResourceReferenceV2, BoundedControlModel):
    # Internal derivation adds one fixed digest field to each bounded MCP tool.
    body_limit: ClassVar[int] = 4 * 1024 * 1024 + 1024 * len(
        ',"semanticFingerprint":"sha256:'.encode("ascii") + b"0" * 64 + b'"'
    )
    schemaVersion: Literal[1]
    configuration: PluginConfigurationV1
    tools: list[PluginDeclarationV1] = Field(max_length=1024)

    @model_validator(mode="after")
    def safe_publication(self):
        config = self.configuration
        if (
            config.packageId != self.identity.packageId
            or config.revision != self.configurationRevision
            or config.schemaVersion != 1
        ):
            raise ValueError("configurationIdentityMismatch")
        fields = {slot.fieldId for slot in config.secretSlots}
        if len(fields) != len(config.secretSlots):
            raise ValueError("duplicateSecretSlot")
        for slot in config.secretSlots:
            if slot.componentId != self.identity.packageId:
                raise ValueError("invalidSecretStatus")
        _validate_configuration_metadata(config.configurationSchema, fields)
        for value in (config.ordinarySchema, config.values):
            _reject_secret_metadata(value, fields)
        for tool in self.tools:
            _reject_secret_metadata(tool.model_dump(mode="json", by_alias=True), fields)
        if not isinstance(config.ordinarySchema, dict) or not isinstance(
            config.values, dict
        ):
            raise ValueError("invalidConfiguration")
        if (
            config.ordinarySchema.get("type") != "object"
            or config.ordinarySchema.get("additionalProperties") is not False
        ):
            raise ValueError("invalidOrdinarySchema")
        try:
            valid = validator_for(
                config.ordinarySchema, retriever=_deny_schema_retrieval
            ).is_valid(config.values)
        except Exception:
            raise ValueError("invalidOrdinarySchema") from None
        unprepared = (
            config.revision == 0 and config.effectiveResourceRevision == 0
            and self.configurationRevision == 0 and self.resourceRevision == 0
            and config.values == {}
        )
        if not valid and not unprepared:
            raise ValueError("invalidOrdinaryConfiguration")
        if len({tool.name for tool in self.tools}) != len(self.tools):
            raise ValueError("duplicateToolDeclaration")
        # Reuse the actual MCP discovery normalization authority; a publication
        # remains a declaration and does not create a callable client/tool.
        from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools

        if (
            canonical_digest(
                {"normalizationVersion": 1, "tools": normalize_tools(self.tools)}
            )
            != self.toolCatalogDigest
        ):
            raise ValueError("toolCatalogDigestMismatch")
        if len(self.model_dump_json().encode("utf-8")) > self.body_limit:
            raise ValueError("controlBodyTooLarge")
        return self


class InstalledPluginSubmissionV1(InstalledPluginPublicationV1):
    """Host submits the signed raw MCP declaration; Agent derives semantics."""

    body_limit: ClassVar[int] = 4 * 1024 * 1024
    tools: list[MCPTool] = Field(max_length=1024)


@dataclass(frozen=True, slots=True, init=False)
class VerifiedToolPreviewV1:
    """Internal validated publication, never a tool schema or callable catalog."""

    _payload: bytes = dataclass_field(repr=False)

    def __init__(self, publication: InstalledPluginPublicationV1):
        # Revalidate even when a caller used model_construct/model_copy. Detach
        # mutable nested MCP/schema collections from the supplied object.
        validated = InstalledPluginPublicationV1.model_validate_json(
            publication.model_dump_json()
        )
        object.__setattr__(
            self, "_payload", validated.model_dump_json().encode("utf-8")
        )

    @property
    def publication(self) -> InstalledPluginPublicationV1:
        return InstalledPluginPublicationV1.model_validate_json(self._payload)


class ConnectorDescriptorV2(PluginResourceReferenceV2):
    configurationRevision: Revision
    resourceRevision: Revision
    connectorInstanceId: ConnectorId
    generation: Revision
    url: str = Field(repr=False)
    bearerToken: SecretStr = Field(exclude=True, repr=False)
    softwareIdentity: Annotated[str, Field(pattern=r"^si_[0-9a-f]{32}$")]
    connectionState: ConnectionState
    ordinaryConfiguration: dict = Field(default_factory=dict)

    endpoint = field_validator("url")(
        classmethod(ConnectorDescriptorV1.endpoint.__func__)
    )
    token = field_validator("bearerToken")(
        classmethod(ConnectorDescriptorV1.token.__func__)
    )

    @model_validator(mode="after")
    def safe_ordinary_values(self, info: ValidationInfo):
        publications = (
            info.context.get("publications", {})
            if isinstance(info.context, dict)
            else {}
        )
        publication = publications.get(self.identity.packageId)
        if isinstance(info.context, dict):
            actual_resource = PluginResourceReferenceV2.model_validate(self.model_dump(include=set(PluginResourceReferenceV2.model_fields)))
            publication = info.context.get("resourcePublications", {}).get(actual_resource.model_dump_json(), publication)
        if not isinstance(publication, InstalledPluginPublicationV1):
            if not self.ordinaryConfiguration:
                return self
            raise ValueError("missingValidatedPublication")
        expected = PluginResourceReferenceV2.model_validate(
            publication.model_dump(include=set(PluginResourceReferenceV2.model_fields))
        )
        actual = PluginResourceReferenceV2.model_validate(
            self.model_dump(include=set(PluginResourceReferenceV2.model_fields))
        )
        if actual != expected:
            raise ValueError("publicationResourceMismatch")

        def canonical(value):
            return json.dumps(
                value,
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )

        if canonical(self.ordinaryConfiguration) != canonical(
            publication.configuration.values
        ):
            raise ValueError("publicationConfigurationMismatch")
        fields = {slot.fieldId for slot in publication.configuration.secretSlots}
        _reject_secret_metadata(self.ordinaryConfiguration, fields)
        if not validator_for(
            publication.configuration.ordinarySchema, retriever=_deny_schema_retrieval
        ).is_valid(self.ordinaryConfiguration):
            raise ValueError("invalidOrdinaryConfiguration")
        return self


class HostInstallationViewV1(ExactModel):
    resource: PluginResourceReferenceV2
    enabled: bool
    generation: SafeRevision


class HostExecutionObservationV1(ExactModel):
    """Host safety projection, not the Provider's lifecycle wire protocol."""

    resource: PluginResourceReferenceV2
    generation: Revision
    sequence: Annotated[int, Field(strict=True, ge=0, le=9007199254740991)]
    state: Literal["idle", "running", "unknown", "draining", "unverifiable"]
    ageMilliseconds: Annotated[int, Field(strict=True, ge=0, le=5000)]


class HostSnapshotV2(BoundedControlModel):
    schemaVersion: Literal[2]
    hostGeneration: OperationId
    revision: Revision
    leaseTtlSeconds: Literal[30]
    connectors: list[ConnectorDescriptorV2] = Field(max_length=64)
    installations: list[HostInstallationViewV1] = Field(max_length=64)
    executionObservations: list[HostExecutionObservationV1] = Field(max_length=128)

    @model_validator(mode="after")
    def unique_connectors(self):
        installations = [(item.resource.identity.sourceIdentity, item.resource.identity.packageId) for item in self.installations]
        observations = [item.resource.model_dump_json() for item in self.executionObservations]
        if len(set(installations)) != len(installations) or len(set(observations)) != len(observations):
            raise ValueError("duplicateResourceIdentity")
        for values in (
            [item.connectorInstanceId for item in self.connectors],
            [item.url for item in self.connectors],
            [
                (item.identity.sourceIdentity, item.identity.packageId)
                for item in self.connectors
            ],
        ):
            if len(set(values)) != len(values):
                raise ValueError("duplicateConnectorIdentity")
        if (
            len(
                json.dumps(
                    to_private_host_snapshot_payload(self),
                    separators=(",", ":"),
                    ensure_ascii=False,
                    allow_nan=False,
                ).encode("utf-8")
            )
            > self.body_limit
        ):
            raise ValueError("controlBodyTooLarge")
        return self


def to_private_host_snapshot_payload(snapshot: HostSnapshotV2) -> dict:
    """Fixed Host→Agent transport only; never UI, repr, log or checkpoint data."""
    result = snapshot.model_dump(mode="json")
    for descriptor, payload in zip(
        snapshot.connectors, result["connectors"], strict=True
    ):
        payload["bearerToken"] = descriptor.bearerToken.get_secret_value()
    return result


class ToolPreferenceV2(ExactModel):
    # Raw identity follows the official MCP Tool.name contract. Model aliases
    # are projected separately; V1 keeps its legacy restricted name contract.
    nativeToolName: str
    permission: Literal["disabled", "ask", "allow"]
    semanticFingerprint: Digest


class ToolPreferencesUpdateV2(ExactModel):
    identity: PluginIdentityV2
    expectedRevision: Revision
    tools: list[ToolPreferenceV2] = Field(max_length=1024)

    @model_validator(mode="after")
    def unique_tools(self):
        if len({item.nativeToolName for item in self.tools}) != len(self.tools):
            raise ValueError("duplicateToolPreference")
        return self


class PluginToolsV2(ExactModel):
    schemaVersion: Literal[2] = 2
    identity: PluginIdentityV2
    revision: Revision
    toolCatalogDigest: Digest
    tools: list[PluginDeclarationV1] = Field(max_length=1024)
    activeThreadIds: list[OperationId] = Field(max_length=64)


class PreferenceResponseV2(ExactModel):
    schemaVersion: Literal[2] = 2
    identity: PluginIdentityV2
    revision: Revision
    tools: list[ToolPreferenceV2] = Field(max_length=1024)


class RFEMDiagnosticV2(ExpectedConnectorV1):
    operationId: OperationId
    expectedSecretRevision: Revision
    expectedResourceRevision: Revision
    kind: Literal["applicationInfo"]


class DiagnosticResponseV2(ExactModel):
    schemaVersion: Literal[2] = 2
    operationId: OperationId
    generation: Revision
    revision: Revision
    secretRevision: Revision
    resourceRevision: Revision
    kind: Literal["applicationInfo"]
    status: ConnectionState
    failureCategory: (
        Literal[
            "authenticationFailed",
            "authorizationRestricted",
            "quotaRestricted",
            "apiAccessRestricted",
            "softwareUnavailable",
            "unsupportedSoftwareVersion",
            "transportUnavailable",
            "resultUnknown",
        ]
        | None
    ) = None


class MaintenanceRequestV1(ExactModel):
    operationId: OperationId
    resource: PluginResourceReferenceV2
    expectedRevision: Revision
    action: Literal["update", "uninstall", "purge", "configure", "verify", "activate"]


class MaintenanceCompletionV1(MaintenanceRequestV1):
    observed: Literal["completed", "compensated", "repairRequired", "pendingActivation"]


class MaintenanceDecisionV1(ExactModel):
    operationId: OperationId
    resource: PluginResourceReferenceV2
    revision: Revision
    status: Literal["granted", "busy", "unverifiable"]
    threadIds: list[OperationId] = Field(max_length=64)


class EndTaskRequestV1(ExactModel):
    threadId: OperationId
    checkpointId: SafeReference
    interruptIds: list[SafeReference] = Field(min_length=1, max_length=64)
    requestId: OperationId

    @model_validator(mode="after")
    def unique_interrupts(self):
        if len(set(self.interruptIds)) != len(self.interruptIds):
            raise ValueError("duplicateInterrupt")
        return self


class EndTaskResultV1(ExactModel):
    threadId: OperationId
    requestId: OperationId
    status: Literal["ending", "ended", "externalResultUnknown"]


class EndTaskStateV1(ExactModel):
    """Safe read of the existing coordinator intent, never permission to replay."""

    threadId: OperationId
    result: EndTaskResultV1 | None
    continuation: EndTaskRequestV1 | None

    @model_validator(mode="after")
    def matching_intent(self):
        if self.result is None:
            if self.continuation is not None:
                raise ValueError("missingEndResult")
        elif self.result.threadId != self.threadId:
            raise ValueError("endThreadMismatch")
        elif self.result.status == "ending":
            if (
                self.continuation is None
                or self.continuation.threadId != self.threadId
                or self.continuation.requestId != self.result.requestId
            ):
                raise ValueError("endIntentMismatch")
        elif self.continuation is not None:
            raise ValueError("endContinuationForbidden")
        return self
