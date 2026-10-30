//! Shared publisher verification and canonical serialization.

use std::collections::{BTreeMap, BTreeSet};

use ed25519_dalek::{Signature, VerifyingKey};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sha2::{Digest, Sha256};

use super::{
    catalog::{SignedReleaseV1, SignedSkillReleaseV1},
    types::{valid_digest, valid_domain_id, PluginError, ReleaseManifestV1},
};

pub const PUBLISHER_RFEM_V1_KEY_ID: &str = "rfem-publisher-v1";
pub const PUBLISHER_RHINO_V1_KEY_ID: &str = "rhino-publisher-v1";

pub fn canonical_bytes(value: &impl Serialize) -> Result<Vec<u8>, PluginError> {
    fn ordered(value: Value) -> Value {
        match value {
            Value::Object(object) => {
                let sorted: BTreeMap<_, _> = object
                    .into_iter()
                    .map(|(key, value)| (key, ordered(value)))
                    .collect();
                Value::Object(sorted.into_iter().collect())
            }
            Value::Array(items) => Value::Array(items.into_iter().map(ordered).collect()),
            scalar => scalar,
        }
    }
    let value = serde_json::to_value(value).map_err(|_| PluginError::InvalidContract)?;
    serde_json::to_vec(&ordered(value)).map_err(|_| PluginError::InvalidContract)
}

pub fn sha256(bytes: &[u8]) -> String {
    encode_digest(&Sha256::digest(bytes))
}

pub(crate) fn encode_digest(digest: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut encoded = String::from("sha256:");
    for byte in digest {
        encoded.push(HEX[(byte >> 4) as usize] as char);
        encoded.push(HEX[(byte & 15) as usize] as char);
    }
    encoded
}

pub(crate) type RevokedArchives = BTreeMap<String, BTreeSet<String>>;

pub(crate) fn merge_revocations(target: &mut RevokedArchives, source: &RevokedArchives) {
    for (package, archives) in source {
        target
            .entry(package.clone())
            .or_default()
            .extend(archives.iter().cloned());
    }
}

pub(crate) fn archive_is_revoked(archives: &RevokedArchives, package: &str, digest: &str) -> bool {
    archives
        .get(package)
        .is_some_and(|digests| digests.contains(digest))
}

/// Local Rust authority seam. Shared owners authenticate each call under a
/// short lock; callers must never retain that lock while doing file/native IO.
pub trait ReleaseAuthority {
    fn authenticate_receipt(&self, receipt: &SignedReleaseV1) -> Result<(), PluginError>;
    fn verify_installed(
        &self,
        receipt: &SignedReleaseV1,
        acceptance: &super::marketplace::InstallationAcceptanceV1,
    ) -> Result<VerifiedRelease, PluginError>;
}

impl ReleaseAuthority for PublisherTrust {
    fn authenticate_receipt(&self, receipt: &SignedReleaseV1) -> Result<(), PluginError> {
        PublisherTrust::authenticate_receipt(self, receipt)
    }
    fn verify_installed(
        &self,
        receipt: &SignedReleaseV1,
        acceptance: &super::marketplace::InstallationAcceptanceV1,
    ) -> Result<VerifiedRelease, PluginError> {
        PublisherTrust::verify_installed(self, receipt, acceptance)
    }
}

pub struct PublisherTrust {
    keys: BTreeMap<String, [u8; 32]>,
    scopes: Option<BTreeMap<String, PublisherScope>>,
    revoked_archives: RevokedArchives,
}

/// Protected Host policy, never learned from downloaded publication metadata.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PublisherScope {
    pub repository_identity: String,
    pub release_packages: BTreeSet<String>,
    pub marketplace_packages: BTreeSet<String>,
}

/// Reuse common structural checks while preserving the signed startup-version bytes.
/// Recognition of old signed releases does not authorize their execution.
pub(crate) fn validate_release_structure(release: &ReleaseManifestV1) -> Result<(), PluginError> {
    if !matches!(release.startup_envelope_version, 1..=3) {
        return Err(PluginError::InvalidContract);
    }
    let mut common = release.clone();
    common.startup_envelope_version = 1;
    common.validate()
}

#[derive(Clone)]
pub struct VerifiedRelease {
    pub(crate) signed: SignedReleaseV1,
}

impl VerifiedRelease {
    pub fn manifest(&self) -> &ReleaseManifestV1 {
        &self.signed.release
    }
    pub fn archive_digest(&self) -> &str {
        &self.signed.archive.sha256
    }
    pub fn archive_length(&self) -> u64 {
        self.signed.archive.byte_length
    }
    pub fn archive_url(&self) -> &str {
        &self.signed.archive.url
    }
    /// Unit tests point an already verified release at a loopback fake origin. The signed bytes stay
    /// authoritative: this changes only where the download is attempted, and is unavailable outside
    /// `cfg(test)`.
    #[cfg(test)]
    pub(crate) fn set_archive_url_for_test(&mut self, url: String) {
        self.signed.archive.url = url;
    }
}

impl PublisherTrust {
    pub(crate) fn authenticate_skill_receipt(
        &self,
        signed: &SignedSkillReleaseV1,
    ) -> Result<(), PluginError> {
        if !valid_domain_id(&signed.release.package_id)
            || signed.release.package_id.starts_with("local-")
            || signed.release.release_sequence == 0
            || !signed.release.plugin_version.pre.is_empty()
            || !signed.release.plugin_version.build.is_empty()
            || !valid_digest(&signed.release.files_digest)
            || !valid_digest(&signed.archive.sha256)
            || signed.archive.byte_length == 0
            || signed.archive.byte_length > 1024 * 1024 * 1024
            || !valid_signed_asset_url(&signed.archive.url)
            || signed.expires_at <= signed.not_before
        {
            return Err(PluginError::InvalidContract);
        }
        let url =
            reqwest::Url::parse(&signed.archive.url).map_err(|_| PluginError::InvalidContract)?;
        let prefix = format!(
            "/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-{}-v{}/",
            signed.release.package_id, signed.release.plugin_version
        );
        let name = url
            .path()
            .strip_prefix(&prefix)
            .ok_or(PluginError::InvalidContract)?;
        if name.is_empty() || name.contains('/') || !super::marketplace::safe_view_path(name) {
            return Err(PluginError::InvalidContract);
        }
        if let Some(scopes) = &self.scopes {
            let scope = scopes
                .get(&signed.publisher_key_id)
                .ok_or(PluginError::UntrustedRelease)?;
            if scope.repository_identity != super::marketplace::OFFICIAL_REPOSITORY
                || !scope.release_packages.contains(&signed.release.package_id)
            {
                return Err(PluginError::UntrustedRelease);
            }
        }
        self.verify_signature(
            &signed.publisher_key_id,
            &signed.signing_bytes()?,
            &signed.signature,
        )?;
        Ok(())
    }

    pub fn verify_skill_release(
        &self,
        signed: &SignedSkillReleaseV1,
        now: u64,
        previous: Option<(u64, &str)>,
    ) -> Result<(), PluginError> {
        self.authenticate_skill_receipt(signed)?;
        if signed.revoked
            || archive_is_revoked(
                &self.revoked_archives,
                &signed.release.package_id,
                &signed.archive.sha256,
            )
        {
            return Err(PluginError::ReleaseRevoked);
        }
        if signed.not_before > now || signed.expires_at <= now {
            return Err(PluginError::ReleaseExpired);
        }
        if let Some((sequence, digest)) = previous {
            if signed.release.release_sequence < sequence {
                return Err(PluginError::DowngradeRejected);
            }
            if signed.release.release_sequence == sequence && digest != signed.archive.sha256 {
                return Err(PluginError::ArtifactMismatch);
            }
        }
        Ok(())
    }
    /// Only protected Host configuration may call this; never downloaded key or plugin metadata.
    /// Production embeds its single reviewed policy resource and cannot select another file/URL.
    pub fn from_protected_policy(bytes: &[u8]) -> Result<Self, PluginError> {
        #[derive(Deserialize)]
        #[serde(rename_all = "camelCase", deny_unknown_fields)]
        struct Policy {
            schema_version: u32,
            publishers: BTreeMap<String, Publisher>,
        }
        #[derive(Deserialize)]
        #[serde(rename_all = "camelCase", deny_unknown_fields)]
        struct Publisher {
            public_key: String,
            scope: PublisherScope,
        }
        if bytes.len() > 65536 {
            return Err(PluginError::InvalidContract);
        }
        let policy: Policy =
            serde_json::from_slice(bytes).map_err(|_| PluginError::InvalidContract)?;
        if policy.schema_version != 1
            || policy.publishers.is_empty()
            || policy.publishers.len() > 64
            || policy.publishers.keys().any(|id| !valid_domain_id(id))
        {
            return Err(PluginError::InvalidContract);
        }
        let mut keys = BTreeMap::new();
        let mut scopes = BTreeMap::new();
        for (id, publisher) in policy.publishers {
            let scope = publisher.scope;
            if scope.repository_identity != super::marketplace::OFFICIAL_REPOSITORY
                || scope.release_packages.is_empty()
                || scope.release_packages.len() > 64
                || scope.marketplace_packages.len() > 64
                || scope
                    .release_packages
                    .iter()
                    .chain(&scope.marketplace_packages)
                    .any(|p| !valid_domain_id(p) || !super::marketplace::safe_view_path(p))
            {
                return Err(PluginError::InvalidContract);
            }
            let encoded = publisher.public_key.as_bytes();
            if encoded.len() != 64
                || !encoded
                    .iter()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(b))
            {
                return Err(PluginError::InvalidContract);
            }
            let mut key = [0_u8; 32];
            for (index, pair) in encoded.chunks_exact(2).enumerate() {
                let hex = std::str::from_utf8(pair).map_err(|_| PluginError::InvalidContract)?;
                key[index] =
                    u8::from_str_radix(hex, 16).map_err(|_| PluginError::InvalidContract)?;
            }
            VerifyingKey::from_bytes(&key).map_err(|_| PluginError::InvalidContract)?;
            keys.insert(id.clone(), key);
            scopes.insert(id, scope);
        }
        let released: BTreeSet<_> = scopes
            .values()
            .flat_map(|scope| scope.release_packages.iter())
            .cloned()
            .collect();
        if scopes
            .values()
            .any(|scope| !scope.marketplace_packages.is_subset(&released))
        {
            return Err(PluginError::InvalidContract);
        }
        Ok(Self {
            keys,
            scopes: Some(scopes),
            revoked_archives: BTreeMap::new(),
        })
    }
    pub fn production() -> Self {
        Self::from_protected_policy(include_bytes!(
            "../../../resources/plugins/publisher-trust.v1.json"
        ))
        .expect("bundled reviewed publisher policy")
    }

    pub fn new(keys: impl IntoIterator<Item = (String, [u8; 32])>) -> Self {
        Self {
            keys: keys.into_iter().collect(),
            scopes: None,
            revoked_archives: BTreeMap::new(),
        }
    }

    pub fn with_scopes(
        keys: impl IntoIterator<Item = (String, [u8; 32])>,
        scopes: impl IntoIterator<Item = (String, PublisherScope)>,
    ) -> Self {
        Self {
            keys: keys.into_iter().collect(),
            scopes: Some(scopes.into_iter().collect()),
            revoked_archives: BTreeMap::new(),
        }
    }

    pub(crate) fn retain_revocations(&mut self, archives: &RevokedArchives) {
        merge_revocations(&mut self.revoked_archives, archives);
    }

    /// Exact published proofs are readable during checkpoint replay only. This
    /// does not authorize a market refresh, package installation or execution.
    pub(crate) fn verify_recorded_market_signature(
        &self,
        key_id: &str,
        bytes: &[u8],
        signature: &str,
    ) -> Result<(), PluginError> {
        let digest = sha256(bytes);
        if key_id != PUBLISHER_RFEM_V1_KEY_ID
            || ![
                "sha256:55ae416ef71f0080d8b5ceddfb7b8155a2375a3d78e21abe8c6615ac3c7187d7",
                "sha256:be2cdb931c035d3548d1158866140283470acede784f3de16d4959d877111eb5",
                "sha256:0be66ccff7a8af0f262b0a43333cec5a065196c3263d95fc318897680720bce3",
                "sha256:3386fccb2e27fa728d3f890573d58991eb5c004c0958a89f45fb470ae6a6bb5d",
                "sha256:82d0e6be4824fefdcfdb6abc22f9a50ec8cde716195431cfc42a96e52371c5f0",
            ]
            .contains(&digest.as_str())
        {
            return Err(PluginError::UntrustedRelease);
        }
        self.verify_signature(key_id, bytes, signature)
    }

    pub(crate) fn verify_market_signature(
        &self,
        key_id: &str,
        repository: &str,
        packages: &BTreeSet<String>,
        bytes: &[u8],
        signature: &str,
    ) -> Result<(), PluginError> {
        let scope = self
            .scopes
            .as_ref()
            .and_then(|scopes| scopes.get(key_id))
            .ok_or(PluginError::UntrustedRelease)?;
        if scope.repository_identity != repository
            || scope.marketplace_packages.is_empty()
            || !packages.is_subset(&scope.marketplace_packages)
        {
            return Err(PluginError::UntrustedRelease);
        }
        self.verify_signature(key_id, bytes, signature)
    }

    pub(crate) fn authenticate_receipt(&self, signed: &SignedReleaseV1) -> Result<(), PluginError> {
        validate_release_structure(&signed.release)?;
        if let Some(scopes) = &self.scopes {
            let scope = scopes
                .get(&signed.publisher_key_id)
                .ok_or(PluginError::UntrustedRelease)?;
            if !scope.release_packages.contains(&signed.release.package_id) {
                return Err(PluginError::UntrustedRelease);
            }
        }
        if !valid_signed_asset_url(&signed.archive.url)
            || !valid_digest(&signed.archive.sha256)
            || signed.archive.byte_length == 0
            || signed.archive.byte_length > 1024 * 1024 * 1024
            || signed.expires_at <= signed.not_before
        {
            return Err(PluginError::InvalidContract);
        }
        self.verify_signature(
            &signed.publisher_key_id,
            &signed.signing_bytes()?,
            &signed.signature,
        )
    }

    fn verify_signature(
        &self,
        key_id: &str,
        payload: &[u8],
        signature: &str,
    ) -> Result<(), PluginError> {
        let key = self.keys.get(key_id).ok_or(PluginError::UntrustedRelease)?;
        let key = VerifyingKey::from_bytes(key).map_err(|_| PluginError::UntrustedRelease)?;
        let encoded = signature.as_bytes();
        if encoded.len() != 128
            || !encoded
                .iter()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(b))
        {
            return Err(PluginError::UntrustedRelease);
        }
        let mut bytes = [0_u8; 64];
        for (index, pair) in encoded.chunks_exact(2).enumerate() {
            let hex = std::str::from_utf8(pair).map_err(|_| PluginError::UntrustedRelease)?;
            bytes[index] =
                u8::from_str_radix(hex, 16).map_err(|_| PluginError::UntrustedRelease)?;
        }
        key.verify_strict(payload, &Signature::from_bytes(&bytes))
            .map_err(|_| PluginError::UntrustedRelease)
    }

    pub fn verify_installed(
        &self,
        receipt: &SignedReleaseV1,
        acceptance: &super::marketplace::InstallationAcceptanceV1,
    ) -> Result<VerifiedRelease, PluginError> {
        self.authenticate_receipt(receipt)?;
        if receipt.revoked
            || archive_is_revoked(
                &self.revoked_archives,
                &receipt.release.package_id,
                &receipt.archive.sha256,
            )
        {
            return Err(PluginError::ReleaseRevoked);
        }
        acceptance.verify_binding(receipt)?;
        Ok(VerifiedRelease {
            signed: receipt.clone(),
        })
    }

    pub fn verify(
        &self,
        signed: &SignedReleaseV1,
        now: u64,
        previous: Option<(u64, &str)>,
    ) -> Result<VerifiedRelease, PluginError> {
        self.authenticate_receipt(signed)?;
        if signed.revoked
            || archive_is_revoked(
                &self.revoked_archives,
                &signed.release.package_id,
                &signed.archive.sha256,
            )
        {
            return Err(PluginError::ReleaseRevoked);
        }
        if signed.not_before > now
            || signed.expires_at <= now
            || signed.expires_at <= signed.not_before
        {
            return Err(PluginError::ReleaseExpired);
        }
        if let Some((sequence, digest)) = previous {
            if signed.release.release_sequence < sequence {
                return Err(PluginError::DowngradeRejected);
            }
            if signed.release.release_sequence == sequence && digest != signed.archive.sha256 {
                return Err(PluginError::ArtifactMismatch);
            }
        }
        Ok(VerifiedRelease {
            signed: signed.clone(),
        })
    }
}

fn valid_signed_asset_url(value: &str) -> bool {
    let Ok(url) = reqwest::Url::parse(value) else {
        return false;
    };
    url.scheme() == "https"
        && url.host_str() == Some("github.com")
        && url.username().is_empty()
        && url.password().is_none()
        && url.port().is_none()
        && url.query().is_none()
        && url.fragment().is_none()
        && url
            .path()
            .strip_prefix("/XIAOYUGAN666/opendesign-plugins/releases/download/")
            .is_some_and(|path| {
                let parts: Vec<_> = path.split('/').collect();
                parts.len() == 2 && parts.iter().all(|part| !part.is_empty())
            })
}

#[cfg(test)]
mod official_asset_origin_tests {
    use super::valid_signed_asset_url;
    #[test]
    fn only_official_repository_release_assets_are_installable() {
        let path =
            "/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-rhino-v0.1.19/rhino.zip";
        assert!(valid_signed_asset_url(&format!("https://github.com{path}")));
        for url in [
            "file:///C:/rhino.zip",
            "https://example.com/rhino.zip",
            "https://github.com/other/plugins/releases/download/v1/rhino.zip",
            "https://github.com/XIAOYUGAN666/opendesign-plugins/blob/main/rhino.zip",
        ] {
            assert!(!valid_signed_asset_url(url), "accepted {url}");
        }
    }
}
