use std::{
    fs::{File, OpenOptions},
    io::{Read, Write},
    path::Path,
    sync::{Arc, RwLock},
};

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use tokio::sync::Mutex;
use zeroize::Zeroize;

use super::{
    installer::Installer,
    lifecycle::ProviderLifecycle,
    secrets::{SecretService, SecretValue},
    software_detection::{detect, Compatibility, SoftwareIdentityV1},
    types::PluginError,
};

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginViewV1 {
    pub schema_version: u32,
    pub package_id: String,
    pub display_name: String,
    pub plugin_version: String,
    pub connector_instance_id: Option<String>,
    pub revision: u64,
    pub installation_state: String,
    pub process_state: String,
    pub attachment_state: String,
    pub software_state: String,
    pub credential_configured: bool,
    pub secret_revision: u64,
    pub detected_software: Vec<SoftwareIdentityV1>,
    pub operation_id: Option<String>,
    pub error: Option<PluginError>,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginOperationV1 {
    pub schema_version: u32,
    pub operation_id: String,
    pub state: String,
    pub error: Option<PluginError>,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginLifecycleHintV1 {
    pub connector_instance_id: Option<String>,
    pub generation: Option<u64>,
    pub revision: u64,
    pub operation_id: Option<String>,
}

impl From<&PluginViewV1> for PluginLifecycleHintV1 {
    fn from(plugin: &PluginViewV1) -> Self {
        Self {
            connector_instance_id: plugin.connector_instance_id.clone(),
            generation: None,
            revision: plugin.revision,
            operation_id: plugin.operation_id.clone(),
        }
    }
}

pub struct PluginManager {
    installer: Arc<Installer>,
    secrets: SecretService,
    lifecycle: ProviderLifecycle,
    salt: [u8; 32],
    mutation: Mutex<()>,
}

impl PluginManager {
    pub fn open(root: &Path) -> Result<Self, PluginError> {
        let installer = Arc::new(Installer::open(root)?);
        installer.recover()?;
        let salt = load_salt(root)?;
        #[cfg(windows)]
        let store = Arc::new(super::secrets::WindowsCredentialStore::new()?);
        #[cfg(not(windows))]
        return Err(PluginError::SecretStoreUnavailable);
        Ok(Self {
            secrets: SecretService::new(installer.clone(), store),
            installer,
            lifecycle: ProviderLifecycle::default(),
            salt,
            mutation: Mutex::new(()),
        })
    }

    pub fn list(&self) -> Result<Vec<PluginViewV1>, PluginError> {
        Ok(vec![self.get("dlubal-rfem")?])
    }

    pub fn get(&self, package_id: &str) -> Result<PluginViewV1, PluginError> {
        if package_id != "dlubal-rfem" {
            return Err(PluginError::InvalidContract);
        }
        let software = detect(&self.salt)?;
        let records = self.installer.records()?;
        let record = records
            .installations
            .iter()
            .find(|record| record.release.package_id == package_id);
        let software_state = if software
            .iter()
            .any(|item| item.compatibility == Compatibility::Compatible)
        {
            "compatible"
        } else if software.is_empty() {
            "notDetected"
        } else {
            "unsupported"
        };
        Ok(PluginViewV1 {
            schema_version: 1,
            package_id: package_id.into(),
            display_name: "Dlubal RFEM".into(),
            plugin_version: record.map_or_else(
                || "0.1.0".into(),
                |item| item.release.plugin_version.to_string(),
            ),
            connector_instance_id: record.map(|item| item.connector_instance_id.clone()),
            revision: records.revision,
            installation_state: if record.is_some() {
                "installed"
            } else {
                "notInstalled"
            }
            .into(),
            process_state: "stopped".into(),
            attachment_state: "detached".into(),
            software_state: software_state.into(),
            credential_configured: record.is_some_and(|item| {
                item.secret_revision > 0 && item.pending_secret_revision.is_none()
            }),
            secret_revision: record.map_or(0, |item| item.secret_revision),
            detected_software: software,
            operation_id: None,
            error: None,
        })
    }

    pub async fn install(
        &self,
        package_id: &str,
        _software_identity: &str,
        expected_revision: u64,
    ) -> Result<PluginOperationV1, PluginError> {
        let _guard = self.mutation.lock().await;
        if package_id != "dlubal-rfem" || expected_revision != self.installer.records()?.revision {
            return Err(PluginError::RevisionConflict);
        }
        // Production activation is intentionally closed until a publisher-signed catalog is bundled.
        Err(PluginError::CatalogUnavailable)
    }

    pub async fn set_secret(
        &self,
        connector: &str,
        expected: u64,
        mut value: String,
    ) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        let secret = SecretValue::new(value.as_bytes().to_vec());
        value.zeroize();
        self.secrets.save(connector, expected, &secret?)?;
        self.get("dlubal-rfem")
    }

    pub async fn delete_secret(
        &self,
        connector: &str,
        expected: u64,
    ) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        self.secrets.delete(connector, expected)?;
        self.get("dlubal-rfem")
    }

    pub async fn start(
        &self,
        _connector: &str,
        _expected: u64,
    ) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        Err(PluginError::CatalogUnavailable)
    }

    pub async fn stop(&self, connector: &str, expected: u64) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        if expected != self.installer.records()?.revision {
            return Err(PluginError::RevisionConflict);
        }
        self.lifecycle.stop(connector).await?;
        self.get("dlubal-rfem")
    }

    pub async fn reassign_port(
        &self,
        connector: &str,
        expected: u64,
    ) -> Result<PluginViewV1, PluginError> {
        let _guard = self.mutation.lock().await;
        if expected != self.installer.records()?.revision {
            return Err(PluginError::RevisionConflict);
        }
        let reservation = std::net::TcpListener::bind((std::net::Ipv4Addr::LOCALHOST, 0))
            .map_err(|_| PluginError::StorageUnavailable)?;
        let port = reservation
            .local_addr()
            .map_err(|_| PluginError::StorageUnavailable)?
            .port();
        drop(reservation);
        self.installer.update_record(connector, |record| {
            record.preferred_port = port;
            Ok(())
        })?;
        self.get("dlubal-rfem")
    }

    pub fn export_diagnostics(&self, connector: &str) -> Result<String, PluginError> {
        let plugin = self.get("dlubal-rfem")?;
        if plugin.connector_instance_id.as_deref() != Some(connector) {
            return Err(PluginError::InvalidContract);
        }
        serde_json::to_string(&plugin).map_err(|_| PluginError::StorageUnavailable)
    }

    pub async fn shutdown(&self) {
        self.lifecycle.shutdown().await;
    }
}

fn load_salt(root: &Path) -> Result<[u8; 32], PluginError> {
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

#[derive(Default)]
pub struct PluginManagerState(RwLock<Option<Arc<PluginManager>>>);

impl PluginManagerState {
    pub fn initialize(&self, root: &Path) -> Result<(), PluginError> {
        let manager = Arc::new(PluginManager::open(root)?);
        let mut state = self
            .0
            .write()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if state.is_some() {
            return Err(PluginError::InvalidContract);
        }
        *state = Some(manager);
        Ok(())
    }
    pub fn manager(&self) -> Result<Arc<PluginManager>, PluginError> {
        self.0
            .read()
            .map_err(|_| PluginError::StorageUnavailable)?
            .clone()
            .ok_or(PluginError::StorageUnavailable)
    }
}
