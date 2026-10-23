//! Dlubal RFEM software identity and exact-build compatibility policy.

pub use crate::plugins::host::types::{Compatibility, SoftwareIdentityV1};
use crate::plugins::host::{trust::sha256, types::PluginError};
use std::{
    fs::{File, OpenOptions},
    io::{Read, Write},
    path::Path,
};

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
        product: super::SoftwareDetector::PRODUCT.into(),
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

pub fn load_salt(root: &Path) -> Result<[u8; 32], PluginError> {
    let path = root.join("software-identity-salt.bin");
    let mut salt = [0_u8; 32];
    if path.exists() {
        let mut file = File::open(path).map_err(|_| PluginError::StorageUnavailable)?;
        file.read_exact(&mut salt)
            .map_err(|_| PluginError::StorageUnavailable)?;
        let mut extra = [0_u8; 1];
        if file
            .read(&mut extra)
            .map_err(|_| PluginError::StorageUnavailable)?
            != 0
        {
            return Err(PluginError::Tampered);
        }
    } else {
        getrandom::fill(&mut salt).map_err(|_| PluginError::StorageUnavailable)?;
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)
            .map_err(|_| PluginError::StorageUnavailable)?;
        file.write_all(&salt)
            .map_err(|_| PluginError::StorageUnavailable)?;
        file.sync_all()
            .map_err(|_| PluginError::StorageUnavailable)?;
    }
    Ok(salt)
}
