//! Dlubal RFEM package policy, credential, software, and startup behavior.

pub mod lifecycle;
pub mod secrets;
pub mod software;
#[cfg(windows)]
pub mod software_windows;

use std::{path::Path, sync::Arc};

use crate::plugins::host::{
    catalog::SignedReleaseV1,
    installer::Installer,
    trust::PUBLISHER_RFEM_V1_KEY_ID,
    types::{ComponentV1, PluginError, ReleaseManifestV1},
};

use self::{
    lifecycle::{ProviderLaunch, ProviderLifecycle, ProviderReadyV1},
    secrets::{PluginSecretStore, SecretService, SecretValue},
    software::{Compatibility, SoftwareIdentityV1},
};

const RELEASE_ORIGIN: &str =
    "https://github.com/XIAOYUGAN666/opendesign-plugin-releases/releases/download";

pub struct Package {
    secrets: SecretService,
    lifecycle: ProviderLifecycle,
    salt: [u8; 32],
    #[cfg(test)]
    pub(crate) software_evidence: std::sync::Mutex<Option<Vec<software::SoftwareEvidence>>>,
}

impl Package {
    pub(crate) fn native_secret_store(&self) -> Arc<dyn PluginSecretStore> {
        self.secrets.store()
    }
    pub(crate) fn retain_secret_reference(&self, connector: &str) -> Result<(), PluginError> {
        self.secrets.retain_reference(connector)
    }
    pub(crate) fn owned_secret_reference(
        &self,
        connector: &str,
        field_id: &str,
    ) -> Result<Option<crate::plugins::host::secrets::CredentialReference>, PluginError> {
        self.secrets.owned_reference(connector, field_id)
    }
    pub const ID: &'static str = "dlubal-rfem";
    pub const DISPLAY_NAME: &'static str = "Dlubal RFEM";
    pub const PUBLISHER_KEY_ID: &'static str = PUBLISHER_RFEM_V1_KEY_ID;
    pub const SUPPORTED_BUILD: &'static str = "6.14.0013.249";

    #[cfg(windows)]
    pub fn open(installer: Arc<Installer>, root: &Path) -> Result<Self, PluginError> {
        let store = Arc::new(secrets::WindowsCredentialStore::new()?);
        let salt = software::load_salt(root)?;
        Ok(Self::with_store(installer, store, salt))
    }

    #[cfg(not(windows))]
    pub fn open(_installer: Arc<Installer>, _root: &Path) -> Result<Self, PluginError> {
        Err(PluginError::SecretStoreUnavailable)
    }

    pub fn with_store(
        installer: Arc<Installer>,
        store: Arc<dyn PluginSecretStore>,
        salt: [u8; 32],
    ) -> Self {
        Self {
            secrets: SecretService::new(installer, store),
            lifecycle: ProviderLifecycle::default(),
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

    pub fn compatible_identity(&self, identity: &str) -> Result<SoftwareIdentityV1, PluginError> {
        self.detect()?
            .into_iter()
            .find(|item| {
                item.safe_identity == identity && item.compatibility == Compatibility::Compatible
            })
            .ok_or(PluginError::InvalidContract)
    }

    pub fn supports_build(&self, build: &str) -> bool {
        build == Self::SUPPORTED_BUILD
    }

    pub fn validate_release(release: &ReleaseManifestV1) -> Result<(), PluginError> {
        release.validate()?;
        if release.package_id != Self::ID
            || release.artifact_variant_id != "windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13"
            || release.entrypoint != "runtime/python/python.exe"
            || release.module != "dlubal_rfem_mcp.managed_bootstrap"
            || release.components
                != [ComponentV1 {
                    kind: "provider".into(),
                    id: Self::ID.into(),
                }]
            || release.mcp.transport != "streamable-http"
            || release.mcp.path != "/mcp"
            || release.software.product != Self::ID
            || release.software.major != 6
            || release.software.supported_builds != ["6.14.0013.249"]
            || release.adapter.distribution != "dlubal.api"
            || release.adapter.version != "2.14.13"
        {
            return Err(PluginError::InvalidContract);
        }
        Ok(())
    }

    pub fn validate_signed_release(signed: &SignedReleaseV1) -> Result<(), PluginError> {
        Self::validate_release(&signed.release)?;
        if signed.publisher_key_id != Self::PUBLISHER_KEY_ID {
            return Err(PluginError::UntrustedRelease);
        }
        if signed.archive.url != Self::expected_asset_url(&signed.release)? {
            return Err(PluginError::InvalidContract);
        }
        Ok(())
    }

    pub fn expected_asset_url(release: &ReleaseManifestV1) -> Result<String, PluginError> {
        if release.package_id != Self::ID
            || release.artifact_variant_id != "windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13"
            || !release.plugin_version.pre.is_empty()
            || !release.plugin_version.build.is_empty()
        {
            return Err(PluginError::InvalidContract);
        }
        let version = release.plugin_version.to_string();
        Ok(format!(
            "{RELEASE_ORIGIN}/plugin-dlubal-rfem-v{version}/dlubal-rfem-{version}-windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13.zip"
        ))
    }

    pub fn save_secret(
        &self,
        connector: &str,
        expected_revision: u64,
        value: &SecretValue,
    ) -> Result<u64, PluginError> {
        self.secrets.save(connector, expected_revision, value)
    }

    pub fn delete_secret(
        &self,
        connector: &str,
        expected_revision: u64,
    ) -> Result<u64, PluginError> {
        self.secrets.delete(connector, expected_revision)
    }

    pub fn read_secret_for_start(&self, connector: &str) -> Result<SecretValue, PluginError> {
        self.secrets.read_for_start(connector)
    }

    pub async fn start_provider(
        &self,
        launch: ProviderLaunch,
        secret: &SecretValue,
    ) -> Result<ProviderReadyV1, PluginError> {
        self.lifecycle.start(launch, secret).await
    }

    pub async fn stop_provider(&self, connector: &str) -> Result<(), PluginError> {
        self.lifecycle.stop(connector).await
    }

    pub async fn provider_is_running(&self, connector: &str) -> Result<bool, PluginError> {
        self.lifecycle.is_running(connector).await
    }

    pub async fn shutdown(&self) {
        self.lifecycle.shutdown().await;
    }
}
