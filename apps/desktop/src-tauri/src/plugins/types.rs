use schemars::JsonSchema;
use serde::{Deserialize, Serialize};

pub const MAX_REVISION: u64 = 9_007_199_254_740_991;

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
            && self.package_id == "dlubal-rfem"
            && self.plugin_version.pre.is_empty()
            && self.plugin_version.build.is_empty()
            && (1..=MAX_REVISION).contains(&self.release_sequence)
            && self.artifact_variant_id == "windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13"
            && self.platform.os == "windows"
            && self.platform.architecture == "x86_64"
            && self.host_contract.supports(1)
            && self.agent_contract.supports(1)
            && self.startup_envelope_version == 1
            && self.entrypoint == "runtime/python/python.exe"
            && self.module == "dlubal_rfem_mcp.managed_bootstrap"
            && self.components
                == [ComponentV1 {
                    kind: "provider".into(),
                    id: "dlubal-rfem".into(),
                }]
            && self.mcp.transport == "streamable-http"
            && self.mcp.path == "/mcp"
            && self.software.product == "dlubal-rfem"
            && self.software.major == 6
            && self.software.supported_builds == ["6.14.0013.249"]
            && self.adapter.distribution == "dlubal.api"
            && self.adapter.version == "2.14.13"
            && self.configuration_schema_version == 1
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
