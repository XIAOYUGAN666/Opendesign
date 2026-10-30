//! Protected official market verification and the shared trust/cache owner.
use super::{
    catalog::SignedReleaseV1,
    manifest::parse_plugin_manifest,
    snapshot::{append_json_snapshot, read_json_snapshot},
    trust::{
        archive_is_revoked, canonical_bytes, merge_revocations, sha256, PublisherTrust,
        RevokedArchives, VerifiedRelease,
    },
    types::{
        valid_digest, valid_domain_id, valid_relative_file_path, PluginError, SignedMarketplaceV1,
    },
};
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeMap, BTreeSet},
    ops::Deref,
    path::{Path, PathBuf},
    sync::{Mutex, MutexGuard},
};
pub const OFFICIAL_REPOSITORY: &str = "github:XIAOYUGAN666/opendesign-plugins";
pub const MARKET_PATH: &str = ".agents/plugins/marketplace.json";
pub const SNAPSHOT_PATH: &str = ".agents/plugins/marketplace.snapshot.json";
const MAX_FILE: usize = 1024 * 1024;
const MAX_TREE: usize = 8 * 1024 * 1024;
const MAX_SNAPSHOT: u64 = 48 * 1024 * 1024;
const MAX_LOG: u64 = 256 * 1024 * 1024;
#[derive(Clone, Debug)]
pub struct OfficialSourceV1 {
    repository_identity: String,
}
impl OfficialSourceV1 {
    /// Called by protected Host composition only; there is no URL/configuration IPC.
    pub fn approved() -> Self {
        Self {
            repository_identity: OFFICIAL_REPOSITORY.into(),
        }
    }
}
#[derive(Clone, Debug)]
pub struct VerifiedMarketSnapshot {
    pub digest: String,
    pub commit: String,
    stored: StoredMarket,
    stale: bool,
}

/// In-memory capability minted only after current market and release authorization.
#[derive(Clone)]
pub struct VerifiedSkillPackage {
    pub(crate) receipt: super::catalog::SignedSkillReleaseV1,
    pub(crate) inventory: super::types::StableViewInventoryV1,
    pub(crate) files: BTreeMap<String, Vec<u8>>,
    pub(crate) accepted_at: u64,
}

impl VerifiedSkillPackage {
    pub fn package_id(&self) -> &str {
        &self.receipt.release.package_id
    }
    pub fn file_bytes(&self, path: &str) -> Option<&[u8]> {
        self.files.get(path).map(Vec::as_slice)
    }
}
impl VerifiedMarketSnapshot {
    pub(crate) fn skill_inventory(
        &self,
        package_id: &str,
    ) -> Option<&super::types::StableViewInventoryV1> {
        self.stored
            .envelope
            .views
            .iter()
            .find(|view| view.package_id == package_id)
    }
    pub fn is_stale(&self, now: u64) -> bool {
        self.stale
            || self.stored.envelope.not_before > now
            || self.stored.envelope.expires_at <= now
    }
    /// Exact raw root bytes already authenticated by the signed portable-view inventory.
    /// T12 compares the installed asset root to these bytes before transaction acceptance.
    pub fn plugin_root_bytes(&self, package_id: &str) -> Option<&[u8]> {
        if !valid_domain_id(package_id)
            || !self
                .stored
                .envelope
                .views
                .iter()
                .any(|view| view.package_id == package_id)
        {
            return None;
        }
        self.stored
            .files
            .get(&format!("published/{package_id}/plugin.json"))
            .map(Vec::as_slice)
    }
    pub fn releases(&self) -> impl Iterator<Item = &SignedReleaseV1> {
        self.stored.envelope.releases.iter().filter(|r| !r.revoked)
    }
    pub fn skill_releases(&self) -> impl Iterator<Item = &super::catalog::SignedSkillReleaseV1> {
        self.stored
            .envelope
            .skill_releases
            .iter()
            .filter(|r| !r.revoked)
    }
    /// Exact bytes from this package's authenticated portable inventory only.
    pub fn portable_file_bytes(&self, package_id: &str, relative_path: &str) -> Option<&[u8]> {
        if !valid_domain_id(package_id) || !valid_relative_file_path(relative_path) {
            return None;
        }
        let view = self
            .stored
            .envelope
            .views
            .iter()
            .find(|v| v.package_id == package_id)?;
        if !view.files.iter().any(|file| file.path == relative_path) {
            return None;
        }
        self.stored
            .files
            .get(&format!("published/{package_id}/{relative_path}"))
            .map(Vec::as_slice)
    }
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct StoredMarket {
    commit: String,
    verified_at: u64,
    envelope: SignedMarketplaceV1,
    files: BTreeMap<String, Vec<u8>>,
}
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct TrustCheckpoint {
    sequence: u64,
    digest: String,
    revoked_archives: RevokedArchives,
    statements: Vec<TrustStatement>,
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct TrustStatement {
    envelope: SignedMarketplaceV1,
    authenticated_at: u64,
}
/// Host original transaction fact, not a plugin-directory supplied receipt. T12 owns persistence.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct InstallationAcceptanceV1 {
    receipt_sha256: String,
    archive_sha256: String,
    files_digest: String,
    accepted_at: u64,
    host_contract: u32,
    agent_contract: u32,
    startup_envelope_version: u32,
    software_build: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    plugin_root_digest: Option<String>,
}
impl InstallationAcceptanceV1 {
    pub fn accept(
        verified: &VerifiedRelease,
        accepted_at: u64,
        software_build: &str,
    ) -> Result<Self, PluginError> {
        let r = &verified.signed;
        let acceptance = Self {
            receipt_sha256: sha256(&r.receipt_bytes()?),
            archive_sha256: r.archive.sha256.clone(),
            files_digest: r.release.files_digest.clone(),
            accepted_at,
            host_contract: 1,
            agent_contract: 1,
            startup_envelope_version: r.release.startup_envelope_version,
            software_build: Some(software_build.into()),
            plugin_root_digest: None,
        };
        acceptance.verify_binding(r)?;
        Ok(acceptance)
    }
    /// Package authorization does not invent an observed engineering-software build.
    /// The root digest is a Host transaction fact, not another publisher-signed field.
    pub fn accept_package(
        verified: &VerifiedRelease,
        accepted_at: u64,
        trusted_root: &[u8],
    ) -> Result<Self, PluginError> {
        parse_plugin_manifest(trusted_root)?.verify_receipt(verified.manifest())?;
        let r = &verified.signed;
        let acceptance = Self {
            receipt_sha256: sha256(&r.receipt_bytes()?),
            archive_sha256: r.archive.sha256.clone(),
            files_digest: r.release.files_digest.clone(),
            accepted_at,
            host_contract: 1,
            agent_contract: 1,
            startup_envelope_version: r.release.startup_envelope_version,
            software_build: None,
            plugin_root_digest: Some(sha256(trusted_root)),
        };
        acceptance.verify_binding(r)?;
        Ok(acceptance)
    }
    pub(crate) fn verify_root(&self, root: &[u8]) -> Result<(), PluginError> {
        if self.plugin_root_digest.as_deref() != Some(sha256(root).as_str()) {
            return Err(PluginError::ArtifactMismatch);
        }
        Ok(())
    }
    pub(crate) fn verify_binding(&self, receipt: &SignedReleaseV1) -> Result<(), PluginError> {
        if self.receipt_sha256 != sha256(&receipt.receipt_bytes()?)
            || self.archive_sha256 != receipt.archive.sha256
            || self.files_digest != receipt.release.files_digest
        {
            return Err(PluginError::ArtifactMismatch);
        }
        if self.accepted_at < receipt.not_before || self.accepted_at >= receipt.expires_at {
            return Err(PluginError::ReleaseExpired);
        }
        if !receipt.release.host_contract.supports(self.host_contract)
            || !receipt.release.agent_contract.supports(self.agent_contract)
            || !matches!(self.startup_envelope_version, 1..=3)
            || receipt.release.startup_envelope_version != self.startup_envelope_version
        {
            return Err(PluginError::InvalidContract);
        }
        if let Some(build) = &self.software_build {
            self.verify_compatibility(
                receipt,
                self.host_contract,
                self.agent_contract,
                self.startup_envelope_version,
                build,
            )?;
        }
        Ok(())
    }
    /// Runtime owners must also check the current detected context and revalidate installed files.
    /// Neither an acceptance fact nor receipt authorization substitutes for directory integrity.
    pub fn verify_compatibility(
        &self,
        receipt: &SignedReleaseV1,
        host: u32,
        agent: u32,
        startup: u32,
        build: &str,
    ) -> Result<(), PluginError> {
        if !receipt.release.host_contract.supports(host)
            || !receipt.release.agent_contract.supports(agent)
            || receipt.release.startup_envelope_version != startup
            || !receipt
                .release
                .software
                .supported_builds
                .iter()
                .any(|known| known == build)
        {
            return Err(PluginError::InvalidContract);
        }
        Ok(())
    }
}
pub struct MarketplaceClient {
    root: PathBuf,
    trust: PublisherTrust,
    checkpoint: TrustCheckpoint,
    cached: Option<VerifiedMarketSnapshot>,
    cache_error: Option<PluginError>,
}

/// Stable access to the existing verifier, cache and monotonic trust journal.
/// Process/resource owners keep this handle when the official market changes.
pub struct SharedMarketplace {
    client: Mutex<MarketplaceClient>,
    refresh_gate: tokio::sync::Mutex<()>,
}

pub struct MarketTrustGuard<'a>(MutexGuard<'a, MarketplaceClient>);
impl Deref for MarketTrustGuard<'_> {
    type Target = PublisherTrust;

    fn deref(&self) -> &Self::Target {
        self.0.trust()
    }
}

impl super::trust::ReleaseAuthority for SharedMarketplace {
    fn authenticate_receipt(&self, receipt: &SignedReleaseV1) -> Result<(), PluginError> {
        self.trust()?.authenticate_receipt(receipt)
    }
    fn verify_installed(
        &self,
        receipt: &SignedReleaseV1,
        acceptance: &InstallationAcceptanceV1,
    ) -> Result<super::trust::VerifiedRelease, PluginError> {
        self.trust()?.verify_installed(receipt, acceptance)
    }
}

impl SharedMarketplace {
    pub fn new(client: MarketplaceClient) -> Self {
        Self {
            client: Mutex::new(client),
            refresh_gate: tokio::sync::Mutex::new(()),
        }
    }

    fn lock(&self) -> Result<MutexGuard<'_, MarketplaceClient>, PluginError> {
        self.client
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)
    }

    pub fn cached(&self) -> Option<VerifiedMarketSnapshot> {
        self.lock().ok()?.cached().cloned()
    }

    pub fn cache_error(&self) -> Option<PluginError> {
        match self.lock() {
            Ok(client) => client.cache_error(),
            Err(error) => Some(error),
        }
    }

    /// Only borrow during synchronous validation; do not reenter this owner.
    pub fn trust(&self) -> Result<MarketTrustGuard<'_>, PluginError> {
        Ok(MarketTrustGuard(self.lock()?))
    }

    pub fn authorize_install(
        &self,
        receipt: &SignedReleaseV1,
        now: u64,
    ) -> Result<VerifiedRelease, PluginError> {
        self.lock()?.authorize_install(receipt, now)
    }

    pub fn authorize_skill_install(
        &self,
        package_id: &str,
        now: u64,
    ) -> Result<VerifiedSkillPackage, PluginError> {
        self.lock()?.authorize_skill_install(package_id, now)
    }

    pub fn with_skill_install_authority<T>(
        &self,
        expected: &VerifiedSkillPackage,
        now: u64,
        publish: impl FnOnce() -> Result<T, PluginError>,
    ) -> Result<T, PluginError> {
        let client = self.lock()?;
        let current = client.authorize_skill_install(expected.package_id(), now)?;
        if current.receipt != expected.receipt
            || current.inventory != expected.inventory
            || current.files != expected.files
        {
            return Err(PluginError::RevisionConflict);
        }
        publish()
    }

    pub fn refresh_tree(
        &self,
        source: &OfficialSourceV1,
        commit: &str,
        files: BTreeMap<String, Vec<u8>>,
        now: u64,
    ) -> Result<VerifiedMarketSnapshot, PluginError> {
        self.lock()?.refresh_tree(source, commit, files, now)
    }

    /// Linearize final synchronous publication with current market authority.
    pub fn with_install_authority<T>(
        &self,
        receipt: &SignedReleaseV1,
        root: &[u8],
        current_time: impl FnOnce() -> Result<u64, PluginError>,
        publish: impl FnOnce() -> Result<T, PluginError>,
    ) -> Result<T, PluginError> {
        let client = self.lock()?;
        client.authorize_install(receipt, current_time()?)?;
        if client
            .cached()
            .and_then(|snapshot| snapshot.plugin_root_bytes(&receipt.release.package_id))
            != Some(root)
        {
            return Err(PluginError::ArtifactMismatch);
        }
        publish()
    }

    pub async fn refresh(
        &self,
        source: &OfficialSourceV1,
    ) -> Result<VerifiedMarketSnapshot, PluginError> {
        self.refresh_with_authority(source, || async { Ok(()) })
            .await
    }

    /// Apply authenticated safety facts before slower tree requests. The hook
    /// uses the existing Host/Agent control owner, outside the verifier lock.
    pub async fn refresh_with_authority<F, Fut>(
        &self,
        source: &OfficialSourceV1,
        after_header: F,
    ) -> Result<VerifiedMarketSnapshot, PluginError>
    where
        F: FnOnce() -> Fut,
        Fut: std::future::Future<Output = Result<(), PluginError>>,
    {
        let _refresh = self.refresh_gate.lock().await;
        let header = download_market_header(source).await?;
        let authorization = (|| {
            let mut client = self.lock()?;
            client.authenticate_market_provenance(source, &header.envelope, header.now)?;
            client.retain_authenticated(&header.envelope, header.now)?;
            client.validate_install_authorization(&header.envelope, header.now)?;
            client.verify_release_progress(&header.envelope)
        })();
        // Retention can change in-memory safety facts even if its journal/tree
        // subsequently fails. Never keep advertising old execution eligibility.
        after_header().await?;
        authorization?;
        let files = download_market_files(&header).await?;
        self.lock()?
            .refresh_tree(source, &header.commit, files, now()?)
    }
}
impl MarketplaceClient {
    pub fn open(root: &Path, trust: PublisherTrust) -> Result<Self, PluginError> {
        let checkpoint: TrustCheckpoint = read_json_snapshot(
            &root.join("market-trust.jsonl"),
            None,
            MAX_SNAPSHOT,
            MAX_LOG,
        )?
        .unwrap_or_default();
        if checkpoint.statements.len() > 1024
            || (checkpoint.sequence == 0
                && (!checkpoint.digest.is_empty() || !checkpoint.revoked_archives.is_empty()))
            || (checkpoint.sequence > 0 && !valid_digest(&checkpoint.digest))
            || checkpoint
                .revoked_archives
                .iter()
                .any(|(package, digests)| {
                    !valid_domain_id(package)
                        || digests.is_empty()
                        || digests.iter().any(|digest| !valid_digest(digest))
                })
        {
            return Err(PluginError::Tampered);
        }
        let mut result = Self {
            root: root.into(),
            trust,
            checkpoint,
            cached: None,
            cache_error: None,
        };
        let mut rebuilt = TrustCheckpoint::default();
        for fact in &result.checkpoint.statements {
            result
                .authenticate_market_provenance(
                    &OfficialSourceV1::approved(),
                    &fact.envelope,
                    fact.authenticated_at,
                )
                .or_else(|error| {
                    if error != PluginError::UntrustedRelease
                        || fact.envelope.not_before > fact.authenticated_at
                    {
                        return Err(error);
                    }
                    result.trust.verify_recorded_market_signature(
                        &fact.envelope.publisher_key_id,
                        &marketplace_signing_bytes(&fact.envelope)?,
                        &fact.envelope.signature,
                    )
                })?;
            if fact.envelope.sequence > rebuilt.sequence {
                rebuilt.sequence = fact.envelope.sequence;
                rebuilt.digest = sha256(&marketplace_signing_bytes(&fact.envelope)?);
            }
            merge_revocations(
                &mut rebuilt.revoked_archives,
                &result.authentic_revocations(&fact.envelope, fact.authenticated_at),
            );
        }
        if rebuilt.sequence != result.checkpoint.sequence
            || rebuilt.digest != result.checkpoint.digest
            || rebuilt.revoked_archives != result.checkpoint.revoked_archives
        {
            return Err(PluginError::Tampered);
        }
        result.trust.retain_revocations(&rebuilt.revoked_archives);
        // Cache availability is separate from the independently authenticated trust owner.
        // Losing only cache bytes must never discard hard revocations or fake an empty market.
        match result.load_cache() {
            Ok(cached) => result.cached = cached,
            Err(error) => result.cache_error = Some(error),
        }
        Ok(result)
    }
    fn load_cache(&self) -> Result<Option<VerifiedMarketSnapshot>, PluginError> {
        let stored: Option<StoredMarket> = read_json_snapshot(
            &self.root.join("market-cache.jsonl"),
            None,
            MAX_SNAPSHOT,
            MAX_LOG,
        )?;
        let Some(stored) = stored else {
            return Ok(None);
        };
        self.authenticate_market_provenance(
            &OfficialSourceV1::approved(),
            &stored.envelope,
            stored.verified_at,
        )?;
        self.validate_install_authorization(&stored.envelope, stored.verified_at)?;
        verify_tree(&stored.commit, &stored.files, &stored.envelope)?;
        let raw = stored
            .files
            .get(SNAPSHOT_PATH)
            .ok_or(PluginError::Tampered)?;
        let actual: SignedMarketplaceV1 =
            serde_json::from_slice(raw).map_err(|_| PluginError::Tampered)?;
        if actual != stored.envelope || stored.envelope.sequence > self.checkpoint.sequence {
            return Err(PluginError::Tampered);
        }
        let digest = sha256(&marketplace_signing_bytes(&stored.envelope)?);
        let stale = stored.envelope.sequence < self.checkpoint.sequence
            || self.checkpoint.statements.iter().any(|fact| {
                fact.envelope.sequence == stored.envelope.sequence
                    && marketplace_signing_bytes(&fact.envelope)
                        .is_ok_and(|bytes| sha256(&bytes) != digest)
            });
        Ok(Some(VerifiedMarketSnapshot {
            digest: stored.envelope.marketplace_sha256.clone(),
            commit: stored.commit.clone(),
            stale,
            stored,
        }))
    }
    pub fn cached(&self) -> Option<&VerifiedMarketSnapshot> {
        self.cached.as_ref()
    }
    pub fn trust(&self) -> &PublisherTrust {
        &self.trust
    }
    pub fn cache_error(&self) -> Option<PluginError> {
        self.cache_error
    }
    /// Deterministic byte-tree seam. Inputs have no trust until every signed binding is verified.
    /// Production transport obtains these bytes from one immutable Git commit, never local roots.
    pub fn refresh_tree(
        &mut self,
        source: &OfficialSourceV1,
        commit: &str,
        files: BTreeMap<String, Vec<u8>>,
        now: u64,
    ) -> Result<VerifiedMarketSnapshot, PluginError> {
        if !valid_commit(commit) {
            return Err(PluginError::InvalidContract);
        }
        let raw = files
            .get(SNAPSHOT_PATH)
            .filter(|b| b.len() <= MAX_FILE)
            .ok_or(PluginError::InvalidContract)?;
        let envelope: SignedMarketplaceV1 =
            serde_json::from_slice(raw).map_err(|_| PluginError::InvalidContract)?;
        self.authenticate_market_provenance(source, &envelope, now)?;
        // Authentic tombstones survive even if discovery or a subsequent file fetch is unusable.
        self.retain_authenticated(&envelope, now)?;
        self.validate_install_authorization(&envelope, now)?;
        self.verify_release_progress(&envelope)?;
        if self.market_is_superseded(&envelope)? {
            return Err(PluginError::ArtifactMismatch);
        }
        verify_tree(commit, &files, &envelope)?;
        let files = files
            .into_iter()
            .filter(|(path, _)| {
                path == MARKET_PATH || path == SNAPSHOT_PATH || path.starts_with("published/")
            })
            .collect();
        let stored = StoredMarket {
            commit: commit.into(),
            verified_at: now,
            envelope,
            files,
        };
        let unchanged = self.cached.as_ref().is_some_and(|cached| {
            cached.stored.commit == stored.commit
                && cached.stored.envelope == stored.envelope
                && cached.stored.files == stored.files
        });
        if !unchanged {
            append_json_snapshot(
                &self.root.join("market-cache.jsonl"),
                &stored,
                MAX_SNAPSHOT,
                MAX_LOG,
            )?;
        }
        let verified = VerifiedMarketSnapshot {
            digest: stored.envelope.marketplace_sha256.clone(),
            commit: commit.into(),
            stored,
            stale: false,
        };
        self.cached = Some(verified.clone());
        self.cache_error = None;
        Ok(verified)
    }
    fn authenticate_market_provenance(
        &self,
        source: &OfficialSourceV1,
        envelope: &SignedMarketplaceV1,
        now: u64,
    ) -> Result<(), PluginError> {
        if source.repository_identity != OFFICIAL_REPOSITORY
            || envelope.repository_identity != source.repository_identity
            || envelope.marketplace_schema_version != 1
            || envelope.sequence == 0
            || envelope.releases.len() > 64
            || envelope.skill_releases.len() > 64
            || envelope.views.len() > 64
            || !valid_digest(&envelope.marketplace_sha256)
        {
            return Err(PluginError::InvalidContract);
        }
        let packages = envelope
            .releases
            .iter()
            .map(|r| r.release.package_id.clone())
            .chain(
                envelope
                    .skill_releases
                    .iter()
                    .map(|r| r.release.package_id.clone()),
            )
            .chain(envelope.views.iter().map(|v| v.package_id.clone()))
            .collect();
        self.trust.verify_market_signature(
            &envelope.publisher_key_id,
            &envelope.repository_identity,
            &packages,
            &marketplace_signing_bytes(envelope)?,
            &envelope.signature,
        )?;
        // Expiry is an INSTALL authorization limit. Future/invalid provenance is not authority.
        if envelope.not_before > now || envelope.expires_at <= envelope.not_before {
            return Err(PluginError::ReleaseExpired);
        }
        Ok(())
    }
    fn authentic_revocations(&self, envelope: &SignedMarketplaceV1, now: u64) -> RevokedArchives {
        let mut archives = RevokedArchives::new();
        for receipt in envelope.releases.iter().filter(|r| {
            r.revoked
                && r.not_before <= now
                && self.trust.authenticate_receipt(r).is_ok()
                && validate_official_archive(r).is_ok()
        }) {
            archives
                .entry(receipt.release.package_id.clone())
                .or_default()
                .insert(receipt.archive.sha256.clone());
        }
        for receipt in envelope.skill_releases.iter().filter(|r| {
            r.revoked && r.not_before <= now && self.trust.authenticate_skill_receipt(r).is_ok()
        }) {
            archives
                .entry(receipt.release.package_id.clone())
                .or_default()
                .insert(receipt.archive.sha256.clone());
        }
        archives
    }
    fn validate_install_authorization(
        &self,
        envelope: &SignedMarketplaceV1,
        now: u64,
    ) -> Result<(), PluginError> {
        if envelope.not_before > now || envelope.expires_at <= now {
            return Err(PluginError::ReleaseExpired);
        }
        let mut archives = BTreeSet::new();
        let mut active = BTreeSet::new();
        for receipt in &envelope.releases {
            self.trust.authenticate_receipt(receipt)?;
            validate_official_archive(receipt)?;
            if receipt.not_before > now || (!receipt.revoked && receipt.expires_at <= now) {
                return Err(PluginError::ReleaseExpired);
            }
            if !archives.insert(&receipt.archive.sha256)
                || (!receipt.revoked && !active.insert(&receipt.release.package_id))
            {
                return Err(PluginError::InvalidContract);
            }
        }
        for receipt in &envelope.skill_releases {
            self.trust.authenticate_skill_receipt(receipt)?;
            if receipt.not_before > now || (!receipt.revoked && receipt.expires_at <= now) {
                return Err(PluginError::ReleaseExpired);
            }
            if !archives.insert(&receipt.archive.sha256)
                || (!receipt.revoked && !active.insert(&receipt.release.package_id))
            {
                return Err(PluginError::InvalidContract);
            }
        }
        Ok(())
    }
    pub fn authorize_install(
        &self,
        receipt: &SignedReleaseV1,
        now: u64,
    ) -> Result<VerifiedRelease, PluginError> {
        let cached = self
            .cached
            .as_ref()
            .ok_or(PluginError::CatalogUnavailable)?;
        if cached.is_stale(now) || cached.stored.envelope.sequence != self.checkpoint.sequence {
            return Err(PluginError::ReleaseExpired);
        }
        if !cached
            .stored
            .envelope
            .releases
            .iter()
            .any(|r| r == receipt && !r.revoked)
        {
            return Err(PluginError::UntrustedRelease);
        }
        self.trust.verify(receipt, now, None)
    }

    pub fn authorize_skill_install(
        &self,
        package_id: &str,
        now: u64,
    ) -> Result<VerifiedSkillPackage, PluginError> {
        let cached = self
            .cached
            .as_ref()
            .ok_or(PluginError::CatalogUnavailable)?;
        if cached.is_stale(now) || cached.stored.envelope.sequence != self.checkpoint.sequence {
            return Err(PluginError::ReleaseExpired);
        }
        let receipt = cached
            .stored
            .envelope
            .skill_releases
            .iter()
            .find(|item| item.release.package_id == package_id && !item.revoked)
            .ok_or(PluginError::UntrustedRelease)?;
        self.trust.verify_skill_release(receipt, now, None)?;
        let inventory = cached
            .stored
            .envelope
            .views
            .iter()
            .find(|view| view.package_id == package_id)
            .ok_or(PluginError::ArtifactMismatch)?;
        let files = inventory
            .files
            .iter()
            .map(|file| {
                let value = cached
                    .portable_file_bytes(package_id, &file.path)
                    .ok_or(PluginError::ArtifactMismatch)?;
                Ok((file.path.clone(), value.to_vec()))
            })
            .collect::<Result<BTreeMap<_, _>, PluginError>>()?;
        Ok(VerifiedSkillPackage {
            receipt: receipt.clone(),
            inventory: inventory.clone(),
            files,
            accepted_at: now,
        })
    }

    /// Resolve main once; every subsequent tree/file request carries that immutable commit.
    pub async fn refresh(
        &mut self,
        source: &OfficialSourceV1,
    ) -> Result<VerifiedMarketSnapshot, PluginError> {
        let header = download_market_header(source).await?;
        self.authenticate_market_provenance(source, &header.envelope, header.now)?;
        self.retain_authenticated(&header.envelope, header.now)?;
        self.validate_install_authorization(&header.envelope, header.now)?;
        self.verify_release_progress(&header.envelope)?;
        let files = download_market_files(&header).await?;
        self.refresh_tree(source, &header.commit, files, now()?)
    }

    fn retain_authenticated(
        &mut self,
        envelope: &SignedMarketplaceV1,
        now: u64,
    ) -> Result<(), PluginError> {
        let digest = sha256(&marketplace_signing_bytes(envelope)?);
        // Authenticated supersession is already known even if durable storage later fails.
        if let Some(cached) = &mut self.cached {
            if envelope.sequence > cached.stored.envelope.sequence
                || (envelope.sequence == cached.stored.envelope.sequence
                    && digest != sha256(&marketplace_signing_bytes(&cached.stored.envelope)?))
            {
                cached.stale = true;
            }
        }
        let progress_error = if envelope.sequence < self.checkpoint.sequence {
            Some(PluginError::DowngradeRejected)
        } else if envelope.sequence == self.checkpoint.sequence && digest != self.checkpoint.digest
        {
            Some(PluginError::ArtifactMismatch)
        } else {
            None
        };
        let mut checkpoint = self.checkpoint.clone();
        if envelope.sequence > checkpoint.sequence {
            checkpoint.sequence = envelope.sequence;
            checkpoint.digest = digest.clone();
        }
        merge_revocations(
            &mut checkpoint.revoked_archives,
            &self.authentic_revocations(envelope, now),
        );
        self.trust.retain_revocations(&checkpoint.revoked_archives);
        let new_revokes = checkpoint.revoked_archives != self.checkpoint.revoked_archives;
        let new_statement = !checkpoint.statements.iter().any(|fact| {
            marketplace_signing_bytes(&fact.envelope).is_ok_and(|bytes| sha256(&bytes) == digest)
        });
        if new_statement || new_revokes {
            if checkpoint.statements.len() >= 1024 {
                return Err(PluginError::StorageUnavailable);
            }
            checkpoint.statements.push(TrustStatement {
                envelope: envelope.clone(),
                authenticated_at: now,
            });
            append_json_snapshot(
                &self.root.join("market-trust.jsonl"),
                &checkpoint,
                MAX_SNAPSHOT,
                MAX_LOG,
            )?;
            self.checkpoint = checkpoint;
            if let Some(cached) = &mut self.cached {
                let cached_digest = sha256(&marketplace_signing_bytes(&cached.stored.envelope)?);
                cached.stale = cached.stored.envelope.sequence < self.checkpoint.sequence
                    || self.checkpoint.statements.iter().any(|fact| {
                        fact.envelope.sequence == cached.stored.envelope.sequence
                            && marketplace_signing_bytes(&fact.envelope)
                                .is_ok_and(|bytes| sha256(&bytes) != cached_digest)
                    });
            }
        }
        match progress_error {
            Some(error) => Err(error),
            None => Ok(()),
        }
    }

    fn market_is_superseded(&self, envelope: &SignedMarketplaceV1) -> Result<bool, PluginError> {
        let digest = sha256(&marketplace_signing_bytes(envelope)?);
        Ok(envelope.sequence < self.checkpoint.sequence
            || self.checkpoint.statements.iter().any(|fact| {
                fact.envelope.sequence == envelope.sequence
                    && marketplace_signing_bytes(&fact.envelope)
                        .is_ok_and(|bytes| sha256(&bytes) != digest)
            }))
    }
    fn verify_release_progress(&self, envelope: &SignedMarketplaceV1) -> Result<(), PluginError> {
        for receipt in envelope.releases.iter().filter(|r| !r.revoked) {
            for prior in self
                .checkpoint
                .statements
                .iter()
                .filter(|fact| {
                    fact.envelope.not_before <= fact.authenticated_at
                        && fact.envelope.expires_at > fact.authenticated_at
                })
                .flat_map(|fact| {
                    fact.envelope.releases.iter().filter(move |r| {
                        r.not_before <= fact.authenticated_at
                            && r.expires_at > fact.authenticated_at
                    })
                })
                .filter(|r| {
                    !r.revoked
                        && self.trust.authenticate_receipt(r).is_ok()
                        && validate_official_archive(r).is_ok()
                        && r.release.package_id == receipt.release.package_id
                        && r.release.artifact_variant_id == receipt.release.artifact_variant_id
                })
            {
                if receipt.release.release_sequence < prior.release.release_sequence {
                    return Err(PluginError::DowngradeRejected);
                }
                if receipt.release.release_sequence == prior.release.release_sequence
                    && receipt.archive.sha256 != prior.archive.sha256
                    && !archive_is_revoked(
                        &self.checkpoint.revoked_archives,
                        &receipt.release.package_id,
                        &prior.archive.sha256,
                    )
                {
                    return Err(PluginError::ArtifactMismatch);
                }
            }
        }
        for receipt in envelope.skill_releases.iter().filter(|r| !r.revoked) {
            for prior in self
                .checkpoint
                .statements
                .iter()
                .filter(|fact| {
                    fact.envelope.not_before <= fact.authenticated_at
                        && fact.envelope.expires_at > fact.authenticated_at
                })
                .flat_map(|fact| {
                    fact.envelope.skill_releases.iter().filter(move |r| {
                        r.not_before <= fact.authenticated_at
                            && r.expires_at > fact.authenticated_at
                    })
                })
                .filter(|r| {
                    !r.revoked
                        && r.release.package_id == receipt.release.package_id
                        && self.trust.authenticate_skill_receipt(r).is_ok()
                })
            {
                if receipt.release.release_sequence < prior.release.release_sequence {
                    return Err(PluginError::DowngradeRejected);
                }
                if receipt.release.release_sequence == prior.release.release_sequence
                    && (receipt.archive.sha256 != prior.archive.sha256
                        || receipt.release.files_digest != prior.release.files_digest)
                    && !archive_is_revoked(
                        &self.checkpoint.revoked_archives,
                        &prior.release.package_id,
                        &prior.archive.sha256,
                    )
                {
                    return Err(PluginError::ArtifactMismatch);
                }
            }
        }
        Ok(())
    }
}

struct MarketHeader {
    client: reqwest::Client,
    commit: String,
    snapshot: Vec<u8>,
    envelope: SignedMarketplaceV1,
    now: u64,
}

async fn download_market_header(source: &OfficialSourceV1) -> Result<MarketHeader, PluginError> {
    if source.repository_identity != OFFICIAL_REPOSITORY {
        return Err(PluginError::InvalidContract);
    }
    let client = super::download::client()?;
    let bytes = source_bytes(
        &client,
        "https://api.github.com/repos/XIAOYUGAN666/opendesign-plugins/commits/main",
        MAX_FILE,
    )
    .await?;
    #[derive(Deserialize)]
    struct Commit {
        sha: String,
    }
    let commit: Commit =
        serde_json::from_slice(&bytes).map_err(|_| PluginError::DownloadRejected)?;
    if !valid_commit(&commit.sha) {
        return Err(PluginError::DownloadRejected);
    }
    let snapshot_url = raw_url(&commit.sha, SNAPSHOT_PATH)?;
    let snapshot = source_bytes(&client, &snapshot_url, MAX_FILE).await?;
    let envelope: SignedMarketplaceV1 =
        serde_json::from_slice(&snapshot).map_err(|_| PluginError::InvalidContract)?;
    let now = now()?;
    Ok(MarketHeader {
        client,
        commit: commit.sha,
        snapshot,
        envelope,
        now,
    })
}

async fn download_market_files(
    header: &MarketHeader,
) -> Result<BTreeMap<String, Vec<u8>>, PluginError> {
    let tree_url = format!(
        "https://api.github.com/repos/XIAOYUGAN666/opendesign-plugins/git/trees/{}?recursive=1",
        header.commit
    );
    let tree = source_bytes(&header.client, &tree_url, 2 * MAX_FILE).await?;
    let paths = published_tree_paths(&tree)?;
    let mut files = BTreeMap::from([(SNAPSHOT_PATH.into(), header.snapshot.clone())]);
    let raw = source_bytes(
        &header.client,
        &raw_url(&header.commit, MARKET_PATH)?,
        MAX_FILE,
    )
    .await?;
    files.insert(MARKET_PATH.into(), raw);
    let expected: BTreeSet<_> = header
        .envelope
        .views
        .iter()
        .flat_map(|v| {
            v.files
                .iter()
                .map(move |f| format!("published/{}/{}", v.package_id, f.path))
        })
        .collect();
    if paths != expected {
        return Err(PluginError::ArtifactMismatch);
    }
    let mut total = files.values().map(Vec::len).sum::<usize>();
    for path in paths {
        let bytes =
            source_bytes(&header.client, &raw_url(&header.commit, &path)?, MAX_FILE).await?;
        total = total
            .checked_add(bytes.len())
            .ok_or(PluginError::DownloadRejected)?;
        if total > MAX_TREE {
            return Err(PluginError::DownloadRejected);
        }
        files.insert(path, bytes);
    }
    Ok(files)
}

fn raw_url(commit: &str, path: &str) -> Result<String, PluginError> {
    if !valid_commit(commit) || !safe_view_path(path) {
        return Err(PluginError::DownloadRejected);
    }
    Ok(format!(
        "https://raw.githubusercontent.com/XIAOYUGAN666/opendesign-plugins/{commit}/{path}"
    ))
}
/// Fixed credential-free source URLs only. No URL from discovery is used as a request target.
pub fn validated_marketplace_source_url(value: &str) -> Result<reqwest::Url, PluginError> {
    let url = reqwest::Url::parse(value).map_err(|_| PluginError::DownloadRejected)?;
    if url.scheme() != "https"
        || !url.username().is_empty()
        || url.password().is_some()
        || url.port().is_some()
        || url.fragment().is_some()
    {
        return Err(PluginError::DownloadRejected);
    }
    match url.host_str() {
        Some("raw.githubusercontent.com") => {
            let path = url
                .path()
                .strip_prefix("/XIAOYUGAN666/opendesign-plugins/")
                .ok_or(PluginError::DownloadRejected)?;
            let (commit, path) = path.split_once('/').ok_or(PluginError::DownloadRejected)?;
            if !valid_commit(commit)
                || !safe_view_path(path)
                || url.query().is_some()
                || !(path == MARKET_PATH || path == SNAPSHOT_PATH || path.starts_with("published/"))
            {
                return Err(PluginError::DownloadRejected);
            }
        }
        Some("api.github.com") => {
            let path = url
                .path()
                .strip_prefix("/repos/XIAOYUGAN666/opendesign-plugins/")
                .ok_or(PluginError::DownloadRejected)?;
            let allowed = (path == "commits/main" && url.query().is_none())
                || path.strip_prefix("git/trees/").is_some_and(|commit| {
                    valid_commit(commit) && url.query() == Some("recursive=1")
                });
            if !allowed {
                return Err(PluginError::DownloadRejected);
            }
        }
        _ => return Err(PluginError::DownloadRejected),
    }
    // URL parsing must not silently normalize traversal or alternative spelling into approval.
    if url.as_str() != value {
        return Err(PluginError::DownloadRejected);
    }
    Ok(url)
}
async fn source_bytes(
    client: &reqwest::Client,
    url: &str,
    maximum: usize,
) -> Result<Vec<u8>, PluginError> {
    let url = validated_marketplace_source_url(url)?;
    let deadline = std::time::Duration::from_secs(30);
    let mut response = tokio::time::timeout(
        deadline,
        client
            .get(url)
            .header(reqwest::header::USER_AGENT, "desktop-plugin-host")
            .send(),
    )
    .await
    .map_err(|_| PluginError::DownloadFailed)?
    .map_err(|_| PluginError::DownloadFailed)?;
    // Redirects are deliberately rejected: fixed GitHub API/raw endpoints need no redirect.
    if !response.status().is_success()
        || response
            .content_length()
            .is_some_and(|length| length > maximum as u64)
    {
        return Err(PluginError::DownloadRejected);
    }
    let mut bytes = Vec::new();
    while let Some(chunk) = tokio::time::timeout(deadline, response.chunk())
        .await
        .map_err(|_| PluginError::DownloadFailed)?
        .map_err(|_| PluginError::DownloadFailed)?
    {
        if bytes.len().saturating_add(chunk.len()) > maximum {
            return Err(PluginError::DownloadRejected);
        }
        bytes.extend_from_slice(&chunk);
    }
    Ok(bytes)
}
/// Validate Git's complete metadata inventory; symlinks/submodules never become view files.
pub fn published_tree_paths(raw: &[u8]) -> Result<BTreeSet<String>, PluginError> {
    #[derive(Deserialize)]
    struct Tree {
        truncated: bool,
        tree: Vec<Entry>,
    }
    #[derive(Deserialize)]
    struct Entry {
        path: String,
        mode: String,
        #[serde(rename = "type")]
        kind: String,
    }
    if raw.len() > 2 * MAX_FILE {
        return Err(PluginError::DownloadRejected);
    }
    let tree: Tree = serde_json::from_slice(raw).map_err(|_| PluginError::DownloadRejected)?;
    if tree.truncated || tree.tree.len() > 8192 {
        return Err(PluginError::DownloadRejected);
    }
    let mut folded = BTreeSet::new();
    let mut paths = BTreeSet::new();
    for entry in tree.tree {
        if entry.path.len() > 512 || !folded.insert(entry.path.to_ascii_lowercase()) {
            return Err(PluginError::DownloadRejected);
        }
        if entry.path == "published" || entry.path.starts_with("published/") {
            if !safe_view_path(&entry.path) {
                return Err(PluginError::UnsafeArchive);
            }
            match (entry.kind.as_str(), entry.mode.as_str()) {
                ("tree", "040000") => {}
                ("blob", "100644" | "100755") => {
                    paths.insert(entry.path);
                }
                _ => return Err(PluginError::UnsafeArchive),
            }
        }
    }
    if paths.len() > 1024 {
        return Err(PluginError::DownloadRejected);
    }
    Ok(paths)
}

fn now() -> Result<u64, PluginError> {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs())
        .map_err(|_| PluginError::ReleaseExpired)
}
fn valid_commit(commit: &str) -> bool {
    commit.len() == 40
        && commit
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}
fn validate_official_archive(receipt: &SignedReleaseV1) -> Result<(), PluginError> {
    let url =
        reqwest::Url::parse(&receipt.archive.url).map_err(|_| PluginError::DownloadRejected)?;
    let prefix = format!(
        "/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-{}-v{}/",
        receipt.release.package_id, receipt.release.plugin_version
    );
    let filename = url
        .path()
        .strip_prefix(&prefix)
        .ok_or(PluginError::DownloadRejected)?;
    if !safe_view_path(filename) || filename.contains('/') {
        return Err(PluginError::DownloadRejected);
    }
    Ok(())
}
pub fn safe_view_path(path: &str) -> bool {
    valid_relative_file_path(path)
        && path.split('/').all(|part| {
            let stem = part.split('.').next().unwrap_or("").to_ascii_uppercase();
            !part.ends_with('.')
                && !matches!(
                    stem.as_str(),
                    "CON" | "PRN" | "AUX" | "NUL" | "CONIN$" | "CONOUT$"
                )
                && !(stem.len() == 4
                    && (stem.starts_with("COM") || stem.starts_with("LPT"))
                    && matches!(stem.as_bytes()[3], b'1'..=b'9'))
        })
}
fn verify_tree(
    commit: &str,
    files: &BTreeMap<String, Vec<u8>>,
    envelope: &SignedMarketplaceV1,
) -> Result<(), PluginError> {
    if !valid_commit(commit)
        || files.len() > 2048
        || files.values().any(|b| b.len() > MAX_FILE)
        || files.values().map(Vec::len).sum::<usize>() > MAX_TREE
    {
        return Err(PluginError::InvalidContract);
    }
    let raw = files.get(MARKET_PATH).ok_or(PluginError::InvalidContract)?;
    if sha256(raw) != envelope.marketplace_sha256 {
        return Err(PluginError::ArtifactMismatch);
    }
    let mut expected_paths = BTreeSet::new();
    let mut folded = BTreeSet::new();
    let mut names = BTreeSet::new();
    let mut discoveries = Vec::new();
    let active: BTreeMap<_, _> = envelope
        .releases
        .iter()
        .filter(|r| !r.revoked)
        .map(|r| (r.release.package_id.as_str(), r))
        .collect();
    let active_skills: BTreeMap<_, _> = envelope
        .skill_releases
        .iter()
        .filter(|r| !r.revoked)
        .map(|r| (r.release.package_id.as_str(), r))
        .collect();
    for view in &envelope.views {
        if !valid_domain_id(&view.package_id)
            || view.source_path != format!("./published/{}", view.package_id)
            || !names.insert(&view.package_id)
            || view.files.is_empty()
            || view.files.len() > 1024
        {
            return Err(PluginError::InvalidContract);
        }
        let prefix = format!("published/{}/", view.package_id);
        let mut relative = BTreeSet::new();
        for file in &view.files {
            let path = format!("{prefix}{}", file.path);
            if !safe_view_path(&file.path)
                || file.byte_length > MAX_FILE as u64
                || !valid_digest(&file.sha256)
                || !expected_paths.insert(path.clone())
                || !folded.insert(path.to_ascii_lowercase())
            {
                return Err(PluginError::UnsafeArchive);
            }
            let bytes = files.get(&path).ok_or(PluginError::ArtifactMismatch)?;
            if bytes.len() as u64 != file.byte_length || sha256(bytes) != file.sha256 {
                return Err(PluginError::ArtifactMismatch);
            }
            relative.insert(file.path.as_str());
        }
        let root = files
            .get(&format!("{prefix}plugin.json"))
            .ok_or(PluginError::ArtifactMismatch)?;
        let parsed = parse_plugin_manifest(root)?;
        if let Some(receipt) = active_skills.get(view.package_id.as_str()) {
            if active.contains_key(view.package_id.as_str())
                || sha256(&canonical_bytes(&view.files)?) != receipt.release.files_digest
            {
                return Err(PluginError::ArtifactMismatch);
            }
            parsed.verify_skill_receipt(&receipt.release)?;
            if !relative.contains("plugin.json")
                || !relative
                    .iter()
                    .any(|p| p.starts_with("skills/") && p.ends_with("/SKILL.md"))
            {
                return Err(PluginError::InvalidContract);
            }
            for path in &relative {
                if *path == "plugin.json" || *path == "README.md" {
                    continue;
                }
                let Some(rest) = path.strip_prefix("skills/") else {
                    return Err(PluginError::UnsafeArchive);
                };
                let (skill, _) = rest.split_once('/').ok_or(PluginError::InvalidContract)?;
                if !valid_domain_id(skill)
                    || !relative.contains(format!("skills/{skill}/SKILL.md").as_str())
                {
                    return Err(PluginError::InvalidContract);
                }
                let extension = path.rsplit('.').next().unwrap_or("").to_ascii_lowercase();
                if matches!(
                    extension.as_str(),
                    "exe" | "dll" | "pyd" | "so" | "dylib" | "zip" | "yak" | "key" | "pem"
                ) {
                    return Err(PluginError::UnsafeArchive);
                }
                if path.ends_with(".md")
                    && files.get(&format!("{prefix}{path}")).is_some_and(|bytes| {
                        std::str::from_utf8(bytes).is_err() || bytes.contains(&0)
                    })
                {
                    return Err(PluginError::InvalidContract);
                }
                if path.ends_with("/SKILL.md") && !rest.trim_end_matches("/SKILL.md").contains('/')
                {
                    let content = files
                        .get(&format!("{prefix}{path}"))
                        .ok_or(PluginError::ArtifactMismatch)?;
                    let (name, _) = crate::plugins::skill_files::frontmatter(&[(
                        "SKILL.md".into(),
                        content.clone(),
                    )])
                    .map_err(|_| PluginError::InvalidContract)?;
                    if name != skill {
                        return Err(PluginError::InvalidContract);
                    }
                }
            }
            discoveries.push(serde_json::json!({"name":parsed.identity.package_id,"source":{"source":"local","path":view.source_path},"policy":{"installation":"AVAILABLE","authentication":"ON_USE"},"category":"Engineering Design"}));
            continue;
        }
        let receipt = active
            .get(view.package_id.as_str())
            .ok_or(PluginError::ArtifactMismatch)?;
        parsed.verify_receipt(&receipt.release)?;
        let native = parsed.native.as_ref().ok_or(PluginError::InvalidContract)?;
        if ![
            "plugin.json",
            "README.md",
            "tool-preview.json",
            native.configuration_schema_path.as_str(),
        ]
        .iter()
        .all(|p| relative.contains(p))
            || relative.contains("mcp.json")
        {
            return Err(PluginError::InvalidContract);
        }
        let preview = files
            .get(&format!("{prefix}tool-preview.json"))
            .ok_or(PluginError::ArtifactMismatch)?;
        if sha256(preview) != receipt.release.tool_catalog_digest {
            return Err(PluginError::ArtifactMismatch);
        }
        for path in &relative {
            if let Some(rest) = path.strip_prefix("skills/") {
                let (skill, _) = rest.split_once('/').ok_or(PluginError::InvalidContract)?;
                if skill.is_empty()
                    || !relative.contains(format!("skills/{skill}/SKILL.md").as_str())
                {
                    return Err(PluginError::InvalidContract);
                }
            }
            let extension = path.rsplit('.').next().unwrap_or("").to_ascii_lowercase();
            let portable = matches!(
                *path,
                "plugin.json" | "README.md" | "tool-preview.json" | "hooks.json"
            ) || *path == native.configuration_schema_path
                || (!path.contains('/') && path.ends_with(".md"))
                || matches!(
                    path.split('/').next(),
                    Some("skills" | "assets" | "agents" | "commands" | "hooks")
                );
            if !portable
                || matches!(
                    extension.as_str(),
                    "exe" | "dll" | "pyd" | "so" | "dylib" | "zip" | "yak" | "key" | "pem"
                )
            {
                return Err(PluginError::UnsafeArchive);
            }
            if matches!(extension.as_str(), "md" | "json")
                && files
                    .get(&format!("{prefix}{path}"))
                    .is_some_and(|b| b.contains(&0))
            {
                return Err(PluginError::InvalidContract);
            }
        }
        discoveries.push(serde_json::json!({"name":parsed.identity.package_id,"source":{"source":"local","path":view.source_path},"policy":{"installation":"AVAILABLE","authentication":"ON_USE"},"category":"Engineering Design"}));
    }
    if names.len() != active.len() + active_skills.len()
        || files
            .keys()
            .filter(|p| p.starts_with("published/"))
            .any(|p| !expected_paths.contains(p))
    {
        return Err(PluginError::ArtifactMismatch);
    }
    let actual: serde_json::Value =
        serde_json::from_slice(raw).map_err(|_| PluginError::InvalidContract)?;
    let expected = serde_json::json!({"name":"team-stable","interface":{"displayName":"Official stable plugins"},"plugins":discoveries});
    if actual != expected {
        return Err(PluginError::ArtifactMismatch);
    }
    Ok(())
}
/// Producer signs exactly this canonical V1 payload, without rewriting external bytes.
pub fn marketplace_signing_bytes(envelope: &SignedMarketplaceV1) -> Result<Vec<u8>, PluginError> {
    let mut value = serde_json::to_value(envelope).map_err(|_| PluginError::InvalidContract)?;
    let object = value.as_object_mut().ok_or(PluginError::InvalidContract)?;
    object.remove("signature");
    object.insert("signatureSchemaVersion".into(), serde_json::json!(1));
    if let Some(releases) = value
        .get_mut("releases")
        .and_then(serde_json::Value::as_array_mut)
    {
        for receipt in releases {
            if let Some(release) = receipt.get_mut("release") {
                super::catalog::preserve_legacy_build_key(release);
            }
        }
    }
    canonical_bytes(&value)
}
