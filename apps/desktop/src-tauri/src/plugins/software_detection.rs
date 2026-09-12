use super::{trust::sha256, types::PluginError};
use schemars::JsonSchema;
use serde::{Deserialize, Serialize};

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

/// Host-only evidence: deliberately never serialized or exposed through IPC.
pub struct SoftwareEvidence {
    pub registry_identity: String,
    pub canonical_executable: String,
    pub registry_version: String,
    pub file_version: String,
    pub product_version: String,
    pub architecture: String,
    pub executable_digest: String,
    pub trusted_publisher: bool,
}

pub fn assess(evidence: &SoftwareEvidence, salt: &[u8; 32]) -> SoftwareIdentityV1 {
    let mut identity = salt.to_vec();
    for field in [
        &evidence.registry_identity,
        &evidence.canonical_executable,
        &evidence.registry_version,
        &evidence.file_version,
        &evidence.product_version,
        &evidence.architecture,
        &evidence.executable_digest,
    ] {
        identity.extend_from_slice(&(field.len() as u64).to_le_bytes());
        identity.extend_from_slice(field.as_bytes());
    }
    let valid_build = evidence.file_version.split('.').count() == 4
        && evidence.file_version.len() <= 32
        && evidence
            .file_version
            .split('.')
            .all(|part| !part.is_empty() && part.bytes().all(|byte| byte.is_ascii_digit()));
    let compatibility = if !valid_build
        || !evidence.trusted_publisher
        || evidence.architecture != "x86_64"
        || evidence.registry_version != evidence.file_version
        || evidence.product_version != evidence.file_version
    {
        Compatibility::InvalidInstallation
    } else if evidence.file_version == "6.14.0013.249" {
        Compatibility::Compatible
    } else {
        Compatibility::UnsupportedBuild
    };
    SoftwareIdentityV1 {
        safe_identity: format!("si_{}", &sha256(&identity)[7..39]),
        display_name: "Dlubal RFEM".into(),
        product: "rfem".into(),
        exact_build: if valid_build {
            evidence.file_version.clone()
        } else {
            String::new()
        },
        architecture: if evidence.architecture == "x86_64" {
            "x86_64"
        } else {
            "unsupported"
        }
        .into(),
        compatibility,
    }
}

pub fn detect(salt: &[u8; 32]) -> Result<Vec<SoftwareIdentityV1>, PluginError> {
    #[cfg(windows)]
    {
        let evidence = super::software_windows::enumerate()?;
        let mut ids = std::collections::BTreeSet::new();
        Ok(evidence
            .iter()
            .map(|value| assess(value, salt))
            .filter(|value| ids.insert(value.safe_identity.clone()))
            .collect())
    }
    #[cfg(not(windows))]
    {
        let _ = salt;
        Ok(vec![])
    }
}
