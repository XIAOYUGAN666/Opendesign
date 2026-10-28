//! Windows RFEM software detection; plugin identity and credentials belong to the generic Host.

pub mod software;
pub mod service_policy;
#[cfg(windows)]
pub mod software_windows;

use crate::plugins::host::types::PluginError;
use software::SoftwareIdentityV1;
use std::path::Path;

pub struct SoftwareDetector {
    salt: [u8; 32],
    #[cfg(test)]
    pub(crate) software_evidence: std::sync::Mutex<Option<Vec<software::SoftwareEvidence>>>,
}

impl SoftwareDetector {
    pub const PRODUCT: &'static str = "dlubal-rfem";
    pub fn open(root: &Path) -> Result<Self, PluginError> {
        Ok(Self::new(software::load_salt(root)?))
    }

    pub fn new(salt: [u8; 32]) -> Self {
        Self {
            salt,
            #[cfg(test)]
            software_evidence: std::sync::Mutex::new(None),
        }
    }

    pub fn detect(&self) -> Result<Vec<SoftwareIdentityV1>, PluginError> {
        #[cfg(test)]
        if let Some(evidence) = self
            .software_evidence
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .as_ref()
        {
            return Ok(evidence
                .iter()
                .map(|item| software::assess(item, &self.salt))
                .collect());
        }
        software::detect(&self.salt)
    }
}
