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
            url: "https://github.com/XIAOYUGAN666/Opendesign/releases/download/plugin-dlubal-rfem-v0.1.0/dlubal-rfem-0.1.0-windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13.zip".into(),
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
    assert_eq!(
        trust.verify(&release, 150, Some((1, "sha256:other"))).err(),
        Some(PluginError::ArtifactMismatch)
    );
    assert!(trust
        .verify(&release, 150, Some((1, &release.archive.sha256)))
        .is_ok());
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
    let release = SignedReleaseV1 {
        release: ReleaseManifestV1::decode(
            &serde_json::to_vec(&fixtures::release()).unwrap(),
        )
        .unwrap(),
        archive: ArchiveV1 {
            url: "https://github.com/XIAOYUGAN666/Opendesign/releases/download/plugin-dlubal-rfem-v0.1.0/dlubal-rfem-0.1.0-windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13.zip".into(),
            byte_length: 1167,
            sha256: "sha256:81e110679b0c55aa210381b8b45bc2533fbe14b6ed6ab0f3dc36551de60d0ba9".into(),
        },
        publisher_key_id: "publisher-v1".into(),
        not_before: 100,
        expires_at: 4_102_444_800,
        revoked: false,
        signature: "d8d5eb74fdecfd5b2b8cfd57a48bdc7b404718f9fb9e2ebd47761054df028118dffe8e6cfbaf1288f153cfb2f1a99fc427712ef0239c7af61b622b0ec6107807".into(),
    };

    assert!(PublisherTrust::production()
        .verify(&release, 150, None)
        .is_ok());
}
