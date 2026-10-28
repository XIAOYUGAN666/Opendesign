//! Package-neutral release, revision, and safe public error contracts.

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};

pub const MAX_REVISION: u64 = 9_007_199_254_740_991;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SecretSlotV1 {
    pub field_id: String,
    pub component_id: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NativeRoutineV1 {
    pub kind: NativeRoutineKindV1,
    #[schemars(range(min = 1, max = 1))]
    pub version: u32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "kebab-case")]
pub enum NativeRoutineKindV1 {
    ManagedProvider,
    RhinoYakBridge,
}

/// Host extension, never an Agent Plugins standard root field.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NativeExtensionV1 {
    #[schemars(range(min = 1, max = 1))]
    pub protocol_version: u32,
    pub platform: PlatformV1,
    pub host_contract: ContractRange,
    pub agent_contract: ContractRange,
    #[schemars(range(min = 2, max = 2))]
    pub startup_envelope_version: u32,
    pub routine: NativeRoutineV1,
    pub entrypoint: String,
    pub module: String,
    pub components: Vec<ComponentV1>,
    pub mcp: McpTransportV1,
    pub software: SoftwareRequirementV1,
    pub adapter: AdapterV1,
    pub configuration_schema_version: u32,
    pub configuration_schema_path: String,
    pub secret_slots: Vec<SecretSlotV1>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub native: Option<NativePackageV1>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum PluginConnectionStateV1 {
    Unverified,
    MissingSecret,
    StoredUnverified,
    SoftwareUnavailable,
    UnsupportedSoftwareVersion,
    Verifying,
    AuthenticationFailed,
    AuthorizationRestricted,
    QuotaRestricted,
    ApiAccessRestricted,
    Connected,
}

/// Freshness of a connection observation, independent of execution admission.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum PluginConnectionFreshnessV1 {
    Unknown,
    Fresh,
    Stale,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginConnectionObservationV1 {
    pub freshness: PluginConnectionFreshnessV1,
    #[schemars(range(max = MAX_REVISION))]
    pub last_checked_at: Option<u64>,
    #[schemars(range(max = MAX_REVISION))]
    pub last_verified_at: Option<u64>,
}

/// Safe state only. This DTO has no credential value or opaque secret reference.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SecretSlotStatusV1 {
    pub field_id: String,
    pub component_id: String,
    pub required_for_engineering: bool,
    pub configured: bool,
    #[schemars(range(max = MAX_REVISION))]
    pub revision: u64,
    pub status: PluginConnectionStateV1,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginConnectionSettingsV1 {
    pub state: PluginConnectionStateV1,
    pub secret_slots: Vec<SecretSlotStatusV1>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub observation: Option<PluginConnectionObservationV1>,
}

/// Ordinary values are accepted only after validation against the derived schema.
#[derive(Clone, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginConfigurationV1 {
    pub schema_version: u32,
    pub package_id: String,
    #[schemars(range(max = MAX_REVISION))]
    pub revision: u64,
    #[schemars(range(max = MAX_REVISION))]
    pub effective_resource_revision: u64,
    pub pending_apply: bool,
    pub configuration_schema: serde_json::Value,
    pub ordinary_schema: serde_json::Value,
    pub values: serde_json::Value,
    pub secret_slots: Vec<SecretSlotStatusV1>,
}

/// Generic safe view. Legacy callers retain their explicit V1 facade.
#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginViewV2 {
    #[schemars(range(min = 2, max = 2))]
    pub schema_version: u32,
    pub package_id: String,
    pub operation_id: Option<String>,
    pub display_name: String,
    pub description: Option<String>,
    pub plugin_version: Option<String>,
    pub presentation: crate::plugins::presentation::PluginPresentationV2,
    pub mcp_ready: bool,
    pub engineering_ready: bool,
    #[schemars(range(max = MAX_REVISION))]
    pub revision: u64,
    pub enabled: bool,
    pub installation_state: crate::plugins::manager::PluginInstallationStateV1,
    pub connection_settings: PluginConnectionSettingsV1,
    pub error: Option<PluginError>,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginSkillV1 {
    pub skill_id: String,
    pub description: String,
    pub enabled: bool,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginSkillsV1 {
    pub package_id: String,
    #[schemars(range(max = MAX_REVISION))]
    pub revision: u64,
    pub skills: Vec<PluginSkillV1>,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginSkillPreviewV1 {
    pub package_id: String,
    pub skill_id: String,
    #[schemars(range(max = MAX_REVISION))]
    pub revision: u64,
    pub markdown: String,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginLifecycleHintV2 {
    pub package_id: String,
    pub revision: u64,
    pub operation_id: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StableViewFileV1 {
    pub path: String,
    pub byte_length: u64,
    pub sha256: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StableViewInventoryV1 {
    pub package_id: String,
    pub source_path: String,
    pub files: Vec<StableViewFileV1>,
}

/// One signed binding for the official discovery file and its generated views.
/// Runtime verification and origin policy are owned by the later marketplace task.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SignedMarketplaceV1 {
    pub marketplace_schema_version: u32,
    pub repository_identity: String,
    pub sequence: u64,
    pub marketplace_sha256: String,
    pub releases: Vec<super::catalog::SignedReleaseV1>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub skill_releases: Vec<super::catalog::SignedSkillReleaseV1>,
    pub views: Vec<StableViewInventoryV1>,
    pub publisher_key_id: String,
    pub not_before: u64,
    pub expires_at: u64,
    pub signature: String,
}

#[derive(
    Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema, thiserror::Error,
)]
#[serde(rename_all = "camelCase")]
pub enum PluginError {
    #[error("revisionConflict")]
    RevisionConflict,
    #[error("missingSecret")]
    MissingSecret,
    #[error("secretStoreUnavailable")]
    SecretStoreUnavailable,
    #[error("secretStateUnknown")]
    SecretStateUnknown,
    #[error("invalidContract")]
    InvalidContract,
    #[error("untrustedRelease")]
    UntrustedRelease,
    #[error("releaseExpired")]
    ReleaseExpired,
    #[error("releaseRevoked")]
    ReleaseRevoked,
    #[error("downgradeRejected")]
    DowngradeRejected,
    #[error("artifactMismatch")]
    ArtifactMismatch,
    #[error("unsafeArchive")]
    UnsafeArchive,
    #[error("tampered")]
    Tampered,
    #[error("storageUnavailable")]
    StorageUnavailable,
    #[error("downloadFailed")]
    DownloadFailed,
    #[error("downloadRejected")]
    DownloadRejected,
    #[error("operationCancelled")]
    OperationCancelled,
    #[error("operationInterrupted")]
    OperationInterrupted,
    #[error("hostAlreadyRunning")]
    HostAlreadyRunning,
    #[error("providerStartFailed")]
    ProviderStartFailed,
    #[error("providerExited")]
    ProviderExited,
    #[error("portInUse")]
    PortInUse,
    #[error("pluginBusy")]
    PluginBusy,
    #[error("agentUnavailable")]
    AgentUnavailable,
    #[error("attachmentRejected")]
    AttachmentRejected,
    #[error("catalogUnavailable")]
    CatalogUnavailable,
    #[error("unsupportedOperation")]
    UnsupportedOperation,
    #[error("unsupportedRhinoVersion")]
    UnsupportedRhinoVersion,
    #[error("yakUnavailable")]
    YakUnavailable,
    #[error("nativePackageFailed")]
    NativePackageFailed,
    #[error("bridgeRejected")]
    BridgeRejected,
    #[error("bridgeIncompatible")]
    BridgeIncompatible,
    #[error("toolCatalogMismatch")]
    ToolCatalogMismatch,
    #[error("resultUnknown")]
    ResultUnknown,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ContractRange {
    pub min: u32,
    pub max: u32,
}

impl ContractRange {
    pub fn supports(&self, version: u32) -> bool {
        self.min > 0 && self.min <= version && version <= self.max
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PlatformV1 {
    pub os: String,
    pub architecture: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ComponentV1 {
    pub kind: String,
    pub id: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct McpTransportV1 {
    pub transport: String,
    pub path: String,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum Compatibility {
    Compatible,
    UnsupportedBuild,
    InvalidInstallation,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SoftwareIdentityV1 {
    pub safe_identity: String,
    pub display_name: String,
    pub product: String,
    pub exact_build: String,
    pub architecture: String,
    pub compatibility: Compatibility,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SoftwareRequirementV1 {
    pub product: String,
    pub major: u32,
    pub supported_builds: Vec<String>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AdapterV1 {
    pub distribution: String,
    pub version: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NativePackageV1 {
    pub package_id: String,
    #[schemars(with = "String")]
    pub version: semver::Version,
    pub relative_path: String,
    pub sha256: String,
    pub contract_version: u32,
    pub contract_digest: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub capability_digest: Option<String>,
    pub plugin_id: uuid::Uuid,
}

impl NativePackageV1 {
    fn validate(&self) -> bool {
        valid_domain_id(&self.package_id)
            && self.version.pre.is_empty()
            && self.version.build.is_empty()
            && valid_relative_file_path(&self.relative_path)
            && self.relative_path.len() <= 240
            && self.relative_path.ends_with(".yak")
            && valid_digest(&self.sha256)
            && self.contract_version > 0
            && valid_digest(&self.contract_digest)
            && self
                .capability_digest
                .as_ref()
                .is_none_or(|digest| valid_digest(digest))
            && !self.plugin_id.is_nil()
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ReleaseManifestV1 {
    pub manifest_schema_version: u32,
    pub package_id: String,
    #[schemars(with = "String")]
    pub plugin_version: semver::Version,
    pub release_sequence: u64,
    pub artifact_variant_id: String,
    pub platform: PlatformV1,
    pub host_contract: ContractRange,
    pub agent_contract: ContractRange,
    pub startup_envelope_version: u32,
    pub entrypoint: String,
    pub module: String,
    pub components: Vec<ComponentV1>,
    pub mcp: McpTransportV1,
    pub software: SoftwareRequirementV1,
    pub adapter: AdapterV1,
    pub provider_build_id: String,
    pub tool_catalog_digest: String,
    pub configuration_schema_version: u32,
    pub files_digest: String,
    pub sbom_digest: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub native: Option<NativePackageV1>,
}

pub fn valid_digest(value: &str) -> bool {
    value.strip_prefix("sha256:").is_some_and(|hex| {
        hex.len() == 64
            && hex
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    })
}

pub fn valid_connector_id(value: &str) -> bool {
    value.strip_prefix("ci_").is_some_and(|hex| {
        hex.len() == 32
            && hex
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    })
}

pub fn valid_domain_id(value: &str) -> bool {
    let bytes = value.as_bytes();
    !bytes.is_empty()
        && bytes.len() <= 128
        && bytes[0].is_ascii_lowercase()
        && (bytes[bytes.len() - 1].is_ascii_lowercase() || bytes[bytes.len() - 1].is_ascii_digit())
        && bytes.iter().all(|byte| {
            byte.is_ascii_lowercase() || byte.is_ascii_digit() || matches!(byte, b'-' | b'_' | b'.')
        })
        && !value.contains("..")
}

fn valid_component_profile(manifest: &ReleaseManifestV1) -> bool {
    let has_provider = manifest
        .components
        .iter()
        .any(|component| component.kind == "provider" && component.id == manifest.package_id);
    if let Some(native) = &manifest.native {
        manifest.components.len() == 2
            && has_provider
            && manifest
                .components
                .iter()
                .any(|component| component.kind == "native" && component.id == native.package_id)
    } else {
        manifest.components.len() == 1 && has_provider
    }
}

impl ReleaseManifestV1 {
    pub fn decode(bytes: &[u8]) -> Result<Self, PluginError> {
        if bytes.len() > 65536 {
            return Err(PluginError::InvalidContract);
        }
        let manifest: Self =
            serde_json::from_slice(bytes).map_err(|_| PluginError::InvalidContract)?;
        manifest.validate()?;
        Ok(manifest)
    }

    pub fn validate(&self) -> Result<(), PluginError> {
        let supported = self.manifest_schema_version == 1
            && valid_domain_id(&self.package_id)
            && self.plugin_version.pre.is_empty()
            && self.plugin_version.build.is_empty()
            && (1..=MAX_REVISION).contains(&self.release_sequence)
            && valid_domain_id(&self.artifact_variant_id)
            && self.platform.os == "windows"
            && self.platform.architecture == "x86_64"
            && self.host_contract.supports(1)
            && self.agent_contract.supports(1)
            && self.startup_envelope_version == 1
            && valid_entrypoint(&self.entrypoint)
            && valid_module(&self.module)
            && !self.components.is_empty()
            && self.components.len() <= 32
            && self.components.iter().all(|component| {
                valid_domain_id(&component.kind) && valid_domain_id(&component.id)
            })
            && valid_component_profile(self)
            && self.native.as_ref().is_none_or(NativePackageV1::validate)
            && self.mcp.transport == "streamable-http"
            && self.mcp.path == "/mcp"
            && valid_domain_id(&self.software.product)
            && self.software.major > 0
            && !self.software.supported_builds.is_empty()
            && self.software.supported_builds.len() <= 32
            && self.software.supported_builds.iter().all(|build| {
                !build.is_empty()
                    && build.len() <= 64
                    && build.bytes().all(|byte| {
                        byte.is_ascii_alphanumeric() || matches!(byte, b'.' | b'_' | b'-' | b'+')
                    })
            })
            && valid_domain_id(&self.adapter.distribution)
            && semver::Version::parse(&self.adapter.version)
                .is_ok_and(|version| version.pre.is_empty() && version.build.is_empty())
            && self.configuration_schema_version > 0
            && [
                &self.provider_build_id,
                &self.tool_catalog_digest,
                &self.files_digest,
                &self.sbom_digest,
            ]
            .iter()
            .all(|digest| valid_digest(digest));
        if supported {
            Ok(())
        } else {
            Err(PluginError::InvalidContract)
        }
    }
}

fn valid_entrypoint(value: &str) -> bool {
    valid_relative_file_path(value)
}

pub(crate) fn valid_relative_file_path(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 512
        && !value.starts_with('/')
        && !value.contains('\\')
        && value.split('/').all(|segment| {
            !segment.is_empty()
                && segment != "."
                && segment != ".."
                && segment
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'.' | b'_' | b'-'))
        })
}

fn valid_module(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 256
        && value.split('.').all(|segment| {
            !segment.is_empty()
                && segment
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || byte == b'_')
        })
}
