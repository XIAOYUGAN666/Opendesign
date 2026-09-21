//! Shared publisher verification and canonical serialization.

use std::collections::BTreeMap;

use ed25519_dalek::{Signature, VerifyingKey};
use serde::Serialize;
use serde_json::Value;
use sha2::{Digest, Sha256};

use super::{
    catalog::SignedReleaseV1,
    types::{valid_digest, PluginError, ReleaseManifestV1},
};

pub const PUBLISHER_V1_KEY_ID: &str = "publisher-v1";
const PUBLISHER_V1_PUBLIC_KEY: [u8; 32] = [
    0xcc, 0x4d, 0x65, 0xe3, 0x21, 0x41, 0xf8, 0xda, 0x8d, 0xae, 0x87, 0x7d, 0xdd, 0x85, 0x5e, 0x2e,
    0xf2, 0x12, 0xde, 0x85, 0x9b, 0xc7, 0x83, 0x8e, 0x81, 0xe9, 0x5b, 0x0d, 0x83, 0xef, 0x3a, 0xc0,
];
pub const PUBLISHER_RHINO_V1_KEY_ID: &str = "rhino-publisher-v1";
const PUBLISHER_RHINO_V1_PUBLIC_KEY: [u8; 32] = [
    0x21, 0xe3, 0xd6, 0x26, 0xff, 0x79, 0x53, 0x30, 0x43, 0x37, 0xe8, 0xb1, 0xe2, 0x1b, 0xca, 0xec,
    0x86, 0xbd, 0xf7, 0xb7, 0xaa, 0x36, 0x9c, 0x11, 0x46, 0xf2, 0x5c, 0xd0, 0x36, 0x24, 0x51, 0x3b,
];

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

pub struct PublisherTrust {
    keys: BTreeMap<String, [u8; 32]>,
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
    pub fn production() -> Self {
        Self {
            keys: BTreeMap::from([
                (PUBLISHER_V1_KEY_ID.to_string(), PUBLISHER_V1_PUBLIC_KEY),
                (
                    PUBLISHER_RHINO_V1_KEY_ID.to_string(),
                    PUBLISHER_RHINO_V1_PUBLIC_KEY,
                ),
            ]),
        }
    }

    pub fn new(keys: impl IntoIterator<Item = (String, [u8; 32])>) -> Self {
        Self {
            keys: keys.into_iter().collect(),
        }
    }

    pub fn verify(
        &self,
        signed: &SignedReleaseV1,
        now: u64,
        previous: Option<(u64, &str)>,
    ) -> Result<VerifiedRelease, PluginError> {
        signed.release.validate()?;
        if !valid_signed_asset_url(&signed.archive.url)
            || !valid_digest(&signed.archive.sha256)
            || signed.archive.byte_length == 0
            || signed.archive.byte_length > 1024 * 1024 * 1024
        {
            return Err(PluginError::InvalidContract);
        }
        let key = self
            .keys
            .get(&signed.publisher_key_id)
            .ok_or(PluginError::UntrustedRelease)?;
        let key = VerifyingKey::from_bytes(key).map_err(|_| PluginError::UntrustedRelease)?;
        let encoded = signed.signature.as_bytes();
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
        key.verify_strict(&signed.signing_bytes()?, &Signature::from_bytes(&bytes))
            .map_err(|_| PluginError::UntrustedRelease)?;
        if signed.revoked {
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
            .split('/')
            .filter(|segment| !segment.is_empty())
            .count()
            >= 4
}
