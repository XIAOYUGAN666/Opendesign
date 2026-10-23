//! Rhino package owner: software mapping, Yak installation state, and native release policy.

pub mod bridge_control;
pub mod lifecycle;
pub mod software;
pub mod state;
pub mod yak;

use std::{
    path::Path,
    sync::{Arc, Mutex},
};

use crate::plugins::host::{
    catalog::SignedReleaseV1,
    installer::{InstallationRecordV1, Installer},
    trust::PUBLISHER_RHINO_V1_KEY_ID,
    types::{Compatibility, ComponentV1, PluginError, ReleaseManifestV1, SoftwareIdentityV1},
};

use self::bridge_control::{
    authenticate_registration, BridgeAdmissionState, BridgeControlState, BridgeProcessExpectation,
    BridgeReleaseIdentity,
};

use self::{
    software::VerifiedRhinoInstallation,
    state::{
        AttachmentStateV1, InstallationStateV1, JournalPhase, NativeIdentityV1,
        NativeInstallJournalV1, NativeRecoveryAction, ReleaseIdentityV1, RhinoPackageState,
        SoftwareStateV1,
    },
    yak::{SystemYakRunner, YakClient, YakPackageV1, YakProcessRunner, RHINO_BRIDGE_PACKAGE_ID},
};

const BRIDGE_PLUGIN_ID: &str = "74a1e8f4-1134-4686-a3e5-ee8bf393dec9";
const RELEASE_ORIGIN: &str = "https://github.com/XIAOYUGAN666/rhino-mcp-releases/releases/download";

pub struct Package {
    installer: Arc<Installer>,
    state: RhinoPackageState,
    salt: [u8; 32],
    runner: Arc<dyn YakProcessRunner>,
    mutation: Mutex<()>,
    bridge_control: BridgeControlState,
    #[cfg(test)]
    pub(crate) software_evidence: Mutex<Option<Vec<software::SoftwareEvidence>>>,
}

impl Package {
    pub const ID: &'static str = "rhino";
    pub const DISPLAY_NAME: &'static str = "Rhino";
    pub const PUBLISHER_KEY_ID: &'static str = PUBLISHER_RHINO_V1_KEY_ID;

    pub fn open(installer: Arc<Installer>, root: &Path) -> Result<Self, PluginError> {
        let state = RhinoPackageState::open(&root.join("rhino-native-state"))?;
        let salt = software::load_salt(state.storage_root())?;
        Ok(Self {
            installer,
            state,
            salt,
            runner: Arc::new(SystemYakRunner),
            mutation: Mutex::new(()),
            bridge_control: BridgeControlState::default(),
            #[cfg(test)]
            software_evidence: Mutex::new(None),
        })
    }

    pub fn with_runner(
        installer: Arc<Installer>,
        root: &Path,
        runner: Arc<dyn YakProcessRunner>,
        salt: [u8; 32],
    ) -> Result<Self, PluginError> {
        Ok(Self {
            installer,
            state: RhinoPackageState::open(root)?,
            salt,
            runner,
            mutation: Mutex::new(()),
            bridge_control: BridgeControlState::default(),
            #[cfg(test)]
            software_evidence: Mutex::new(None),
        })
    }

    pub fn detect(&self) -> Result<Vec<SoftwareIdentityV1>, PluginError> {
        #[cfg(test)]
        let fixture = self
            .software_evidence
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .clone();
        #[cfg(test)]
        let detected = match fixture {
            Some(evidence) => software::detect_from_evidence(&evidence, &self.salt),
            None => software::detect(&self.salt)?,
        };
        #[cfg(not(test))]
        let detected = software::detect(&self.salt)?;
        let state = if detected
            .iter()
            .any(|value| value.compatibility == Compatibility::Compatible)
        {
            SoftwareStateV1::Compatible
        } else if detected.is_empty() {
            SoftwareStateV1::NotDetected
        } else {
            SoftwareStateV1::Unsupported
        };
        self.state.set_software(state)?;
        Ok(detected)
    }

    pub fn compatible_identity(&self, identity: &str) -> Result<SoftwareIdentityV1, PluginError> {
        Ok(self.compatible_installation(identity)?.identity)
    }

    fn compatible_installation(
        &self,
        identity: &str,
    ) -> Result<VerifiedRhinoInstallation, PluginError> {
        #[cfg(test)]
        if let Some(evidence) = self
            .software_evidence
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .as_ref()
        {
            return evidence
                .iter()
                .find_map(|value| {
                    let detected = software::assess(value, &self.salt);
                    if detected.safe_identity != identity
                        || detected.compatibility != Compatibility::Compatible
                    {
                        return None;
                    }
                    Some(VerifiedRhinoInstallation {
                        identity: detected,
                        rhino_executable: value.rhino_executable.clone()?,
                        yak_executable: value.yak_executable.clone()?,
                        executable_digest: value.executable_digest.clone(),
                    })
                })
                .ok_or(PluginError::InvalidContract);
        }
        let installation = software::compatible_installation(identity, &self.salt)?;
        if !installation.rhino_executable.is_file() {
            return Err(PluginError::InvalidContract);
        }
        Ok(installation)
    }

    #[cfg(windows)]
    pub async fn authenticate_control_pipe(
        &self,
        pipe: bridge_control::ControlPipeServer,
        record: &InstallationRecordV1,
        generation: u64,
        admission: BridgeAdmissionState,
    ) -> Result<bridge_control::BridgeSession<bridge_control::ControlPipeServer>, PluginError> {
        let installation = self.compatible_installation(&record.software_identity)?;
        let expected = BridgeProcessExpectation::for_current_user(
            &installation,
            record.release.software.supported_builds.clone(),
        )?;
        let release = BridgeReleaseIdentity::from_release(&record.release)?;
        authenticate_registration(
            pipe,
            &expected,
            &release,
            admission,
            generation,
            &self.bridge_control,
            bridge_control::inspect_process,
        )
        .await
    }

    pub fn supports_build(build: &str) -> bool {
        let parts: Vec<_> = build.split('.').collect();
        parts.len() == 4
            && parts[0] == "8"
            && parts.iter().all(|part| {
                !part.is_empty()
                    && part.len() <= 8
                    && part.bytes().all(|byte| byte.is_ascii_digit())
            })
    }

    pub fn validate_release(release: &ReleaseManifestV1) -> Result<(), PluginError> {
        crate::plugins::host::trust::validate_release_structure(release)?;
        let native = release
            .native
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        let native_file = format!("native/rhino-mcp-bridge-{}-rh8-win.yak", native.version);
        let adapter_version = semver::Version::parse(&release.adapter.version)
            .map_err(|_| PluginError::InvalidContract)?;
        let plugin_id =
            uuid::Uuid::parse_str(BRIDGE_PLUGIN_ID).map_err(|_| PluginError::InvalidContract)?;
        if release.package_id != Self::ID
            || release.artifact_variant_id != "windows-x86_64-rhino-8"
            || release.entrypoint != "runtime/python/python.exe"
            || release.module != "rhino_mcp.managed_bootstrap"
            || release.components
                != [
                    ComponentV1 {
                        kind: "provider".into(),
                        id: Self::ID.into(),
                    },
                    ComponentV1 {
                        kind: "native".into(),
                        id: RHINO_BRIDGE_PACKAGE_ID.into(),
                    },
                ]
            || release.mcp.transport != "streamable-http"
            || release.mcp.path != "/mcp"
            || release.software.product != Self::ID
            || release.software.major != 8
            || release.software.supported_builds.is_empty()
            || !release
                .software
                .supported_builds
                .iter()
                .all(|build| Self::supports_build(build))
            || release.adapter.distribution != "rhino-common"
            || adapter_version.major != 8
            || !adapter_version.pre.is_empty()
            || !adapter_version.build.is_empty()
            || native.package_id != RHINO_BRIDGE_PACKAGE_ID
            || native.version != release.plugin_version
            || native.relative_path != native_file
            || native.contract_version != 1
            || native
                .capability_digest
                .as_ref()
                .is_none_or(|digest| !crate::plugins::host::types::valid_digest(digest))
            || native.plugin_id != plugin_id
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
            || release.artifact_variant_id != "windows-x86_64-rhino-8"
            || !release.plugin_version.pre.is_empty()
            || !release.plugin_version.build.is_empty()
        {
            return Err(PluginError::InvalidContract);
        }
        let version = release.plugin_version.to_string();
        Ok(format!(
            "{RELEASE_ORIGIN}/plugin-rhino-v{version}/rhino-{version}-windows-x86_64.zip"
        ))
    }

    /// Runs only after the Host has verified and immutably published the outer release, and
    /// before Host commits that release as active. `directory` is supplied by Host, never IPC.
    pub fn install_native(
        &self,
        record: &InstallationRecordV1,
        directory: &Path,
    ) -> Result<(), PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        Self::validate_release(&record.release)?;
        if let Some(package) = self
            .installer
            .package_records()?
            .into_iter()
            .find(|package| package.connector_instance_id == record.connector_instance_id)
        {
            if package.release != record.release
                || package.archive_digest != record.archive_digest
                || package.generation != record.generation
            {
                return Err(PluginError::RevisionConflict);
            }
            self.installer
                .verify_package_directory(directory, &package)?;
        } else {
            self.installer
                .verify_directory(directory, &record.release)?;
        }
        let native = record
            .release
            .native
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        let installation = self.compatible_installation(&record.software_identity)?;
        let archive = directory.join(&native.relative_path);
        let previous_native = self.state.read_journal()?;
        let previous = self
            .installer
            .records()?
            .installations
            .into_iter()
            .find(|item| item.release.package_id == Self::ID)
            .map(|item| ReleaseIdentityV1 {
                package_id: item.release.package_id,
                version: item.release.plugin_version,
                sha256: item.archive_digest,
            })
            .or_else(|| {
                previous_native
                    .filter(|journal| {
                        journal.phase == JournalPhase::Committed
                            && journal.target_release.sha256 != record.archive_digest
                    })
                    .map(|journal| journal.target_release)
            });
        let journal = NativeInstallJournalV1::new(
            ReleaseIdentityV1 {
                package_id: record.release.package_id.clone(),
                version: record.release.plugin_version.clone(),
                sha256: record.archive_digest.clone(),
            },
            previous,
            NativeIdentityV1 {
                package_id: native.package_id.clone(),
                version: native.version.clone(),
                sha256: native.sha256.clone(),
            },
            JournalPhase::Verified,
        );
        self.state.write_journal(&journal)?;
        self.state
            .write_journal(&with_phase(journal.clone(), JournalPhase::NativeInstalling))?;
        let client = YakClient::new(installation.yak_executable, self.runner.clone());
        client.install(&archive)?;
        let installed = client.list()?;
        if !exact_package_present(&installed, &native.package_id, &native.version) {
            let _ = self
                .state
                .set_installation(InstallationStateV1::RepairRequired);
            return Err(PluginError::ArtifactMismatch);
        }
        self.state
            .write_journal(&with_phase(journal, JournalPhase::NativeInstalled))?;
        self.state
            .set_installation(InstallationStateV1::ActivationPending)
    }

    /// Called only after the Host atomically commits the outer `InstallationRecordV1`.
    pub fn finish_native_install(&self, record: &InstallationRecordV1) -> Result<(), PluginError> {
        let mut journal = self
            .state
            .read_journal()?
            .ok_or(PluginError::InvalidContract)?;
        if journal.target_release.package_id != record.release.package_id
            || journal.target_release.version != record.release.plugin_version
            || journal.target_release.sha256 != record.archive_digest
            || journal.phase != JournalPhase::NativeInstalled
        {
            return Err(PluginError::InvalidContract);
        }
        journal.phase = JournalPhase::Committed;
        self.state.write_journal(&journal)?;
        self.state
            .set_installation(InstallationStateV1::ActivationPending)
    }

    /// Observe an earlier apply before deciding whether this is a first native install.
    /// Unknown/conflicting ownership is repair-required, never an invitation to replay Yak.
    pub(crate) fn reconcile_native_install(
        &self,
        record: &InstallationRecordV1,
        directory: &Path,
    ) -> Result<(), PluginError> {
        Self::validate_release(&record.release)?;
        if let Some(journal) = self.pending_install_journal()? {
            let native = record
                .release
                .native
                .as_ref()
                .ok_or(PluginError::InvalidContract)?;
            let same_target = journal.target_release.package_id == record.release.package_id
                && journal.target_release.version == record.release.plugin_version
                && journal.target_release.sha256 == record.archive_digest;
            if !same_target {
                // A completed owned older release may be replaced only after observing its
                // exact disk package. An interrupted/unknown old apply is never replayed.
                if journal.phase != JournalPhase::Committed
                    || journal.target_release.package_id != record.release.package_id
                    || journal.expected_native.package_id != native.package_id
                    || journal.expected_native.version == native.version
                {
                    self.mark_repair_required()?;
                    return Err(PluginError::ResultUnknown);
                }
                let installation = self.compatible_installation(&record.software_identity)?;
                let installed =
                    YakClient::new(installation.yak_executable, self.runner.clone()).list()?;
                if !exact_package_present(
                    &installed,
                    &journal.expected_native.package_id,
                    &journal.expected_native.version,
                ) {
                    self.mark_repair_required()?;
                    return Err(PluginError::ArtifactMismatch);
                }
                self.install_native(record, directory)?;
                return self.finish_native_install(record);
            }
            if journal.target_release.package_id != record.release.package_id
                || journal.target_release.version != record.release.plugin_version
                || journal.target_release.sha256 != record.archive_digest
                || journal.expected_native.package_id != native.package_id
                || journal.expected_native.version != native.version
                || journal.expected_native.sha256 != native.sha256
            {
                self.mark_repair_required()?;
                return Err(PluginError::ArtifactMismatch);
            }
            return match self.recover(Some(record))? {
                NativeRecoveryAction::Consistent | NativeRecoveryAction::MarkCommitted => Ok(()),
                _ => Err(PluginError::ResultUnknown),
            };
        }
        let installation = self.compatible_installation(&record.software_identity)?;
        let installed = YakClient::new(installation.yak_executable, self.runner.clone()).list()?;
        if installed
            .iter()
            .any(|item| item.package_id == RHINO_BRIDGE_PACKAGE_ID)
        {
            self.mark_repair_required()?;
            return Err(PluginError::ArtifactMismatch);
        }
        self.install_native(record, directory)?;
        self.finish_native_install(record)
    }

    pub fn uninstall_native(&self, record: &InstallationRecordV1) -> Result<(), PluginError> {
        let _guard = self
            .mutation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        Self::validate_release(&record.release)?;
        if self.pending_install_journal()?.is_none()
            && self.state()?.installation_state == InstallationStateV1::NotInstalled
        {
            return Ok(());
        }
        let installation = self.compatible_installation(&record.software_identity)?;
        let client = YakClient::new(installation.yak_executable, self.runner.clone());
        let installed = client.list()?;
        let native = record
            .release
            .native
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        let uninstall_result =
            if exact_package_present(&installed, &native.package_id, &native.version) {
                client.uninstall()
            } else if installed
                .iter()
                .any(|item| item.package_id == native.package_id)
            {
                self.state
                    .set_installation(InstallationStateV1::RepairRequired)?;
                return Err(PluginError::ArtifactMismatch);
            } else {
                Ok(())
            };
        // Yak can fail after removing its package. Observe the official
        // inventory before deciding the outcome; never repeat the mutation.
        let after = client.list()?;
        if after
            .iter()
            .any(|item| item.package_id == native.package_id)
        {
            uninstall_result?;
            self.state
                .set_installation(InstallationStateV1::RepairRequired)?;
            return Err(PluginError::ArtifactMismatch);
        }
        self.state.remove_journal()?;
        self.state
            .set_installation(InstallationStateV1::NotInstalled)?;
        self.state.set_connection_and_attachment(
            state::ConnectionStateV1::WaitingForRhino,
            AttachmentStateV1::Detached,
        )
    }

    pub fn state(&self) -> Result<state::RhinoPublicStateV1, PluginError> {
        self.state.snapshot()
    }

    pub fn mark_native_active(&self) -> Result<(), PluginError> {
        self.state
            .set_installation(InstallationStateV1::Installed)?;
        self.state.set_connection_and_attachment(
            state::ConnectionStateV1::Connected,
            AttachmentStateV1::Discovering,
        )
    }

    pub(crate) fn observe_native_loaded(
        &self,
        record: &InstallationRecordV1,
        alive: bool,
    ) -> Result<(), PluginError> {
        Self::validate_release(&record.release)?;
        if alive {
            let journal = self
                .pending_install_journal()?
                .ok_or(PluginError::ResultUnknown)?;
            let native = record
                .release
                .native
                .as_ref()
                .ok_or(PluginError::InvalidContract)?;
            if journal.phase != JournalPhase::Committed
                || journal.target_release.package_id != record.release.package_id
                || journal.target_release.version != record.release.plugin_version
                || journal.target_release.sha256 != record.archive_digest
                || journal.expected_native.package_id != native.package_id
                || journal.expected_native.version != native.version
                || journal.expected_native.sha256 != native.sha256
            {
                return Err(PluginError::ArtifactMismatch);
            }
        }
        self.state.set_installation(if alive {
            InstallationStateV1::Installed
        } else {
            InstallationStateV1::ActivationPending
        })?;
        self.state.set_connection_and_attachment(
            state::ConnectionStateV1::WaitingForRhino,
            AttachmentStateV1::Detached,
        )
    }

    pub fn set_connection_state(
        &self,
        connection: state::ConnectionStateV1,
        attachment: AttachmentStateV1,
    ) -> Result<(), PluginError> {
        self.state
            .set_connection_and_attachment(connection, attachment)
    }

    pub fn pending_install_journal(&self) -> Result<Option<NativeInstallJournalV1>, PluginError> {
        self.state.read_journal()
    }

    pub fn mark_repair_required(&self) -> Result<(), PluginError> {
        self.state
            .set_installation(InstallationStateV1::RepairRequired)
    }

    pub fn recover(
        &self,
        committed_record: Option<&InstallationRecordV1>,
    ) -> Result<NativeRecoveryAction, PluginError> {
        let journal = self.state.read_journal()?;
        if journal.is_none() && committed_record.is_none() {
            self.state
                .set_installation(InstallationStateV1::NotInstalled)?;
            return Ok(NativeRecoveryAction::Consistent);
        }
        // A missing/moved Rhino installation must not prevent the shared Host or RFEM from
        // starting. Keep the Rhino record, fail closed, and expose repair-required state.
        let installation = match committed_record {
            Some(record) => self.compatible_installation(&record.software_identity).ok(),
            None => self
                .detect()?
                .into_iter()
                .find(|item| item.compatibility == Compatibility::Compatible)
                .and_then(|item| self.compatible_installation(&item.safe_identity).ok()),
        };
        let Some(installation) = installation else {
            self.state
                .set_installation(InstallationStateV1::RepairRequired)?;
            return Ok(NativeRecoveryAction::RepairRequired);
        };
        let installed =
            match YakClient::new(installation.yak_executable, self.runner.clone()).list() {
                Ok(installed) => installed,
                Err(_) => {
                    self.state
                        .set_installation(InstallationStateV1::RepairRequired)?;
                    return Ok(NativeRecoveryAction::RepairRequired);
                }
            };
        let committed = committed_record.and_then(committed_identity);
        let action =
            state::recover_native_install(journal.as_ref(), committed.as_ref(), &installed);
        match action {
            NativeRecoveryAction::Consistent | NativeRecoveryAction::MarkCommitted => {
                if let Some(mut journal) = journal {
                    journal.phase = JournalPhase::Committed;
                    self.state.write_journal(&journal)?;
                    self.state
                        .set_installation(InstallationStateV1::ActivationPending)?;
                } else if committed_record.is_some() {
                    self.state
                        .set_installation(InstallationStateV1::ActivationPending)?;
                } else {
                    self.state
                        .set_installation(InstallationStateV1::NotInstalled)?;
                }
            }
            NativeRecoveryAction::AbortKeepPrevious => {
                let previous_is_consistent = match committed_record.and_then(committed_identity) {
                    Some(previous) => exact_package_present(
                        &installed,
                        &previous.native.package_id,
                        &previous.native.version,
                    ),
                    None => installed
                        .iter()
                        .all(|item| item.package_id != RHINO_BRIDGE_PACKAGE_ID),
                };
                if previous_is_consistent {
                    self.state.remove_journal()?;
                    self.state.set_installation(if committed_record.is_some() {
                        InstallationStateV1::Installed
                    } else {
                        InstallationStateV1::NotInstalled
                    })?;
                } else {
                    self.state
                        .set_installation(InstallationStateV1::RepairRequired)?;
                }
            }
            NativeRecoveryAction::RepairRequired | NativeRecoveryAction::CommitTarget => {
                self.state
                    .set_installation(InstallationStateV1::RepairRequired)?;
            }
        }
        Ok(action)
    }
}

fn with_phase(mut journal: NativeInstallJournalV1, phase: JournalPhase) -> NativeInstallJournalV1 {
    journal.phase = phase;
    journal
}

fn exact_package_present(
    packages: &[YakPackageV1],
    package_id: &str,
    version: &semver::Version,
) -> bool {
    let mut matching = packages.iter().filter(|item| item.package_id == package_id);
    matches!(matching.next(), Some(item) if &item.version == version) && matching.next().is_none()
}

fn committed_identity(record: &InstallationRecordV1) -> Option<state::CommittedNativeIdentity> {
    let native = record.release.native.as_ref()?;
    Some(state::CommittedNativeIdentity {
        release: ReleaseIdentityV1 {
            package_id: record.release.package_id.clone(),
            version: record.release.plugin_version.clone(),
            sha256: record.archive_digest.clone(),
        },
        native: NativeIdentityV1 {
            package_id: native.package_id.clone(),
            version: native.version.clone(),
            sha256: native.sha256.clone(),
        },
    })
}
