use desktop_core::plugins::{
    catalog::{ArchiveV1, SignedReleaseV1},
    trust::{canonical_bytes, PublisherTrust},
    types::{PluginError, ReleaseManifestV1},
};
use ed25519_dalek::{Signer, SigningKey};

#[path = "fixtures/plugins/mod.rs"]
mod fixtures;

fn signed() -> (PublisherTrust, SignedReleaseV1) {
    let signing = SigningKey::from_bytes(&[7; 32]);
    let trust =
        PublisherTrust::new([(String::from("test-key"), signing.verifying_key().to_bytes())]);
    let mut release = SignedReleaseV1 {
        release: ReleaseManifestV1::decode(&serde_json::to_vec(&fixtures::release()).unwrap()).unwrap(),
        archive: ArchiveV1 {
            url: "https://github.com/XIAOYUGAN666/opendesign-plugin-releases/releases/download/plugin-dlubal-rfem-v0.1.0/dlubal-rfem-0.1.0-windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13.zip".into(),
            byte_length: 100, sha256: format!("sha256:{}", "1".repeat(64)),
        },
        publisher_key_id: "test-key".into(), not_before: 100, expires_at: 200,
        revoked: false, signature: String::new(),
    };
    release.signature = signing
        .sign(&release.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect();
    (trust, release)
}

#[test]
fn signature_covers_manifest_archive_and_validity() {
    let (trust, release) = signed();
    assert!(trust.verify(&release, 150, None).is_ok());
    let mut changed = release.clone();
    changed.archive.byte_length += 1;
    assert_eq!(
        trust.verify(&changed, 150, None).err(),
        Some(PluginError::UntrustedRelease)
    );
    let mut unknown = release.clone();
    unknown.publisher_key_id = "other".into();
    assert!(trust.verify(&unknown, 150, None).is_err());
    assert_eq!(
        trust.verify(&release, 201, None).err(),
        Some(PluginError::ReleaseExpired)
    );
    let mut revoked = release.clone();
    revoked.revoked = true;
    assert!(trust.verify(&revoked, 150, None).is_err());
}

#[test]
fn downgrade_and_same_version_different_bytes_are_rejected() {
    let (trust, release) = signed();
    assert_eq!(
        trust.verify(&release, 150, Some((2, "sha256:other"))).err(),
        Some(PluginError::DowngradeRejected)
    );
    // A same-sequence release that carries different bytes is a mismatched signed release, not a
    // transport or packaging failure.
    assert_eq!(
        trust.verify(&release, 150, Some((1, "sha256:other"))).err(),
        Some(PluginError::ArtifactMismatch)
    );
    assert!(trust
        .verify(&release, 150, Some((1, &release.archive.sha256)))
        .is_ok());
}

#[test]
fn public_error_categories_stay_stable_and_distinguishable() {
    // The transport/refusal split is part of the public Host contract: the UI must be able to tell
    // "GitHub is unreachable" apart from "the origin served something unusable".
    assert_eq!(
        serde_json::to_string(&PluginError::DownloadFailed).unwrap(),
        "\"downloadFailed\""
    );
    assert_eq!(
        serde_json::to_string(&PluginError::DownloadRejected).unwrap(),
        "\"downloadRejected\""
    );
}

#[test]
fn canonical_metadata_is_stable_and_non_catalog_origins_are_refused() {
    assert_eq!(
        canonical_bytes(&serde_json::json!({"b":1,"a":{"y":2,"x":3}})).unwrap(),
        br#"{"a":{"x":3,"y":2},"b":1}"#
    );
    let (trust, mut release) = signed();
    release.archive.url = "https://untrusted.example/plugin.zip".into();
    assert!(trust.verify(&release, 150, None).is_err());
}

#[test]
fn resolver_selects_the_highest_stable_compatible_release() {
    use desktop_core::plugins::catalog::CatalogV1;

    let (_, signed) = signed();
    let catalog = CatalogV1 {
        catalog_schema_version: 1,
        releases: vec![signed],
    };
    let selected = catalog
        .select_latest("dlubal-rfem", "6.14.0013.249")
        .unwrap();
    assert_eq!(selected.release.plugin_version.to_string(), "0.1.0");
    assert!(catalog
        .select_latest("dlubal-rfem", "6.14.0013.250")
        .is_err());
}

#[test]
fn production_publisher_key_verifies_the_python_signer_contract() {
    use desktop_core::plugins::catalog::CatalogV1;

    let catalog =
        CatalogV1::decode(include_bytes!("../resources/plugins/catalog.v1.json")).unwrap();
    let release = catalog.releases.first().expect("production release");

    assert!(PublisherTrust::production()
        .verify(release, release.not_before + 1, None)
        .is_ok());
}
