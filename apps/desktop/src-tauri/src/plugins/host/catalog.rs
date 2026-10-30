//! Shared signed release and catalog contracts.

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};

use super::{
    trust::{canonical_bytes, validate_release_structure},
    types::{PluginError, ReleaseManifestV1},
};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ArchiveV1 {
    pub url: String,
    pub byte_length: u64,
    pub sha256: String,
}

/// Release identity for a signed package containing static skills and no Connector.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillReleaseV1 {
    pub package_id: String,
    #[schemars(with = "String")]
    pub plugin_version: semver::Version,
    pub release_sequence: u64,
    pub files_digest: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SignedSkillReleaseV1 {
    pub release: SkillReleaseV1,
    pub archive: ArchiveV1,
    pub publisher_key_id: String,
    pub not_before: u64,
    pub expires_at: u64,
    pub revoked: bool,
    pub signature: String,
}

impl SignedSkillReleaseV1 {
    pub fn signing_bytes(&self) -> Result<Vec<u8>, PluginError> {
        #[derive(Serialize)]
        #[serde(rename_all = "camelCase")]
        struct Payload<'a> {
            signature_schema_version: u32,
            release: &'a SkillReleaseV1,
            archive: &'a ArchiveV1,
            publisher_key_id: &'a str,
            not_before: u64,
            expires_at: u64,
            revoked: bool,
        }
        canonical_bytes(&Payload {
            signature_schema_version: 1,
            release: &self.release,
            archive: &self.archive,
            publisher_key_id: &self.publisher_key_id,
            not_before: self.not_before,
            expires_at: self.expires_at,
            revoked: self.revoked,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SignedReleaseV1 {
    pub release: ReleaseManifestV1,
    pub archive: ArchiveV1,
    pub publisher_key_id: String,
    pub not_before: u64,
    pub expires_at: u64,
    pub revoked: bool,
    pub signature: String,
}

impl SignedReleaseV1 {
    pub fn signing_bytes(&self) -> Result<Vec<u8>, PluginError> {
        let mut value = serde_json::to_value(self).map_err(|_| PluginError::InvalidContract)?;
        let object = value.as_object_mut().ok_or(PluginError::InvalidContract)?;
        object.remove("signature");
        object.insert("signatureSchemaVersion".into(), serde_json::json!(1));
        preserve_legacy_build_key(&mut value["release"]);
        canonical_bytes(&value)
    }

    pub(crate) fn receipt_bytes(&self) -> Result<Vec<u8>, PluginError> {
        let mut value = serde_json::to_value(self).map_err(|_| PluginError::InvalidContract)?;
        preserve_legacy_build_key(&mut value["release"]);
        canonical_bytes(&value)
    }
}

/// Releases signed before connector startup v3 used `providerBuildId`. Preserve that exact
/// publisher byte contract while newly signed releases use `connectorBuildId`.
pub(crate) fn preserve_legacy_build_key(release: &mut serde_json::Value) {
    if release["startupEnvelopeVersion"]
        .as_u64()
        .is_some_and(|version| version < 3)
    {
        if let Some(object) = release.as_object_mut() {
            if let Some(value) = object.remove("connectorBuildId") {
                object.insert("providerBuildId".into(), value);
            }
        }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CatalogV1 {
    pub catalog_schema_version: u32,
    pub releases: Vec<SignedReleaseV1>,
}

impl CatalogV1 {
    pub fn decode(bytes: &[u8]) -> Result<Self, PluginError> {
        if bytes.len() > 1024 * 1024 {
            return Err(PluginError::InvalidContract);
        }
        let value: Self =
            serde_json::from_slice(bytes).map_err(|_| PluginError::InvalidContract)?;
        if value.catalog_schema_version != 1 || value.releases.len() > 64 {
            return Err(PluginError::InvalidContract);
        }
        let mut identities = std::collections::BTreeSet::new();
        let mut archives = std::collections::BTreeSet::new();
        for release in &value.releases {
            validate_release_structure(&release.release)?;
            if !archives.insert(&release.archive.sha256)
                || (!release.revoked
                    && !identities.insert((
                        &release.release.package_id,
                        &release.release.plugin_version,
                        &release.release.artifact_variant_id,
                    )))
            {
                return Err(PluginError::InvalidContract);
            }
        }
        Ok(value)
    }

    pub fn select(
        &self,
        package: &str,
        version: &str,
        exact_build: &str,
    ) -> Result<&SignedReleaseV1, PluginError> {
        self.releases
            .iter()
            .find(|entry| {
                entry.release.package_id == package
                    && entry.release.plugin_version.to_string() == version
                    && entry
                        .release
                        .software
                        .supported_builds
                        .iter()
                        .any(|build| build == exact_build)
            })
            .ok_or(PluginError::InvalidContract)
    }

    pub fn select_latest(
        &self,
        package: &str,
        exact_build: &str,
    ) -> Result<&SignedReleaseV1, PluginError> {
        self.releases
            .iter()
            .filter(|entry| {
                !entry.revoked
                    && entry.release.package_id == package
                    && entry.release.plugin_version.pre.is_empty()
                    && entry.release.plugin_version.build.is_empty()
                    && entry
                        .release
                        .software
                        .supported_builds
                        .iter()
                        .any(|build| build == exact_build)
            })
            .max_by(|left, right| {
                left.release
                    .plugin_version
                    .cmp(&right.release.plugin_version)
                    .then(
                        left.release
                            .release_sequence
                            .cmp(&right.release.release_sequence),
                    )
            })
            .ok_or(PluginError::InvalidContract)
    }
}
