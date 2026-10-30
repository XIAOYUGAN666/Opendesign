use desktop_core::plugins::host::{
    catalog::{ArchiveV1, SignedReleaseV1},
    trust::{canonical_bytes, PublisherTrust},
    types::{PluginError, ReleaseManifestV1},
};
use ed25519_dalek::{Signer, SigningKey};

#[test]
#[ignore = "requires the reviewed remotely signed dlubal-rhino receipt"]
fn reviewed_dlubal_rhino_receipt_verifies_with_production_policy() {
    use desktop_core::plugins::host::catalog::SignedSkillReleaseV1;
    let bytes = std::fs::read(std::env::var("REVIEWED_SKILL_RECEIPT").unwrap()).unwrap();
    let receipt: SignedSkillReleaseV1 = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(receipt.release.package_id, "dlubal-rhino");
    assert_eq!(receipt.publisher_key_id, "rfem-publisher-v1");
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_secs();
    assert!(PublisherTrust::production()
        .verify_skill_release(&receipt, now, None)
        .is_ok());
}

#[test]
fn production_scope_authorizes_dlubal_rhino_without_broadening_other_roots() {
    let policy: serde_json::Value = serde_json::from_slice(include_bytes!(
        "../resources/plugins/publisher-trust.v1.json"
    ))
    .unwrap();
    let rfem = &policy["publishers"]["rfem-publisher-v1"]["scope"];
    assert!(rfem["releasePackages"]
        .as_array()
        .unwrap()
        .iter()
        .any(|v| v == "dlubal-rhino"));
    assert!(rfem["marketplacePackages"]
        .as_array()
        .unwrap()
        .iter()
        .any(|v| v == "dlubal-rhino"));
    let rhino = &policy["publishers"]["rhino-publisher-v1"]["scope"];
    assert_eq!(rhino["releasePackages"], serde_json::json!(["rhino"]));
    assert_eq!(rhino["marketplacePackages"], serde_json::json!([]));
}

#[test]
fn signed_skill_only_release_binds_inventory_and_publisher_scope() {
    use desktop_core::plugins::host::catalog::{SignedSkillReleaseV1, SkillReleaseV1};
    use desktop_core::plugins::host::trust::PublisherScope;
    use std::collections::BTreeSet;
    let key = SigningKey::from_bytes(&[7; 32]);
    let trust = PublisherTrust::with_scopes(
        [("test-key".into(), key.verifying_key().to_bytes())],
        [(
            "test-key".into(),
            PublisherScope {
                repository_identity: "github:XIAOYUGAN666/opendesign-plugins".into(),
                release_packages: BTreeSet::from(["skill-pack".into()]),
                marketplace_packages: BTreeSet::new(),
            },
        )],
    );
    let mut signed = SignedSkillReleaseV1 {
        release: SkillReleaseV1 { package_id: "skill-pack".into(), plugin_version: "1.0.0".parse().unwrap(), release_sequence: 1, files_digest: format!("sha256:{}", "a".repeat(64)) },
        archive: ArchiveV1 { url: "https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-skill-pack-v1.0.0/skill-pack.zip".into(), byte_length: 42, sha256: format!("sha256:{}", "b".repeat(64)) },
        publisher_key_id: "test-key".into(), not_before: 100, expires_at: 200, revoked: false, signature: String::new(),
    };
    signed.signature = key
        .sign(&signed.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    assert!(trust.verify_skill_release(&signed, 150, None).is_ok());
    assert_eq!(
        trust.verify_skill_release(&signed, 201, None),
        Err(PluginError::ReleaseExpired)
    );
    assert_eq!(
        trust.verify_skill_release(&signed, 150, Some((2, signed.archive.sha256.as_str()))),
        Err(PluginError::DowngradeRejected)
    );
    signed.release.files_digest = format!("sha256:{}", "c".repeat(64));
    assert_eq!(
        trust.verify_skill_release(&signed, 150, None),
        Err(PluginError::UntrustedRelease)
    );
}

#[path = "fixtures/plugins/mod.rs"]
mod fixtures;

#[path = "fixtures/plugins/rhino_release.rs"]
mod rhino_release;

fn signed() -> (PublisherTrust, SignedReleaseV1) {
    let signing = SigningKey::from_bytes(&[7; 32]);
    let trust =
        PublisherTrust::new([(String::from("test-key"), signing.verifying_key().to_bytes())]);
    let mut release = SignedReleaseV1 {
        release: ReleaseManifestV1::decode(&serde_json::to_vec(&fixtures::release()).unwrap()).unwrap(),
        archive: ArchiveV1 {
            url: "https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-dlubal-rfem-v0.1.0/dlubal-rfem-0.1.0-windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13.zip".into(),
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
#[ignore = "requires exact T35 remotely signed receipts and original candidate archives"]
fn rotated_real_candidate_receipts_match_protected_host_roots() {
    use desktop_core::plugins::host::trust::sha256;
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_secs();
    let trust = PublisherTrust::production();
    for (prefix, package, key_id) in [
        ("RFEM", "dlubal-rfem", "rfem-publisher-v1"),
        ("RHINO", "rhino", "rhino-publisher-v1"),
    ] {
        let receipt: SignedReleaseV1 = serde_json::from_slice(
            &std::fs::read(std::env::var(format!("CANDIDATE_{prefix}_RECEIPT")).unwrap()).unwrap(),
        )
        .unwrap();
        let archive =
            std::fs::read(std::env::var(format!("CANDIDATE_{prefix}_ARCHIVE")).unwrap()).unwrap();
        assert_eq!(receipt.release.package_id, package);
        assert_eq!(receipt.publisher_key_id, key_id);
        assert_eq!(receipt.archive.sha256, sha256(&archive));
        assert_eq!(receipt.archive.byte_length, archive.len() as u64);
        assert!(trust.verify(&receipt, now, None).is_ok());
    }
}

#[test]
fn scoped_host_release_trust_rejects_a_valid_signature_for_another_package() {
    use desktop_core::plugins::host::trust::PublisherScope;
    use std::collections::BTreeSet;
    let (_, release) = signed();
    let signing = SigningKey::from_bytes(&[7; 32]);
    let trust = PublisherTrust::with_scopes(
        [("test-key".into(), signing.verifying_key().to_bytes())],
        [(
            "test-key".into(),
            PublisherScope {
                repository_identity: "github:XIAOYUGAN666/opendesign-plugins".into(),
                release_packages: BTreeSet::from(["rhino".into()]),
                marketplace_packages: BTreeSet::new(),
            },
        )],
    );
    assert_eq!(
        trust.verify(&release, 150, None).err(),
        Some(PluginError::UntrustedRelease)
    );
}

#[test]
fn compiled_publisher_policy_is_typed_closed_and_contains_both_current_roots() {
    let raw = include_bytes!("../resources/plugins/publisher-trust.v1.json");
    assert!(PublisherTrust::from_protected_policy(raw).is_ok());
    let base: serde_json::Value = serde_json::from_slice(raw).unwrap();
    assert!(base["publishers"].get("rfem-publisher-v1").is_some());
    assert!(
        base["publishers"]["rfem-publisher-v1"]["scope"]["releasePackages"]
            .as_array()
            .unwrap()
            .iter()
            .all(|value| value != "rfem-timber-engineering")
    );
    assert!(
        base["publishers"]["rfem-publisher-v1"]["scope"]["marketplacePackages"]
            .as_array()
            .unwrap()
            .iter()
            .all(|value| value != "rfem-timber-engineering")
    );
    assert!(base["publishers"].get("rhino-publisher-v1").is_some());
    for kind in 0..5 {
        let mut bad = base.clone();
        match kind {
            0 => bad["publishers"] = serde_json::json!({}),
            1 => {
                bad["publishers"]["rfem-publisher-v1"]["scope"]["repositoryIdentity"] =
                    serde_json::json!("github:attacker/repo")
            }
            2 => bad["publishers"]["rfem-publisher-v1"]["publicKey"] = serde_json::json!("invalid"),
            3 => {
                bad["publishers"]["rfem-publisher-v1"]["scope"]["unexpected"] =
                    serde_json::json!(true)
            }
            _ => bad["schemaVersion"] = serde_json::json!(2),
        };
        assert!(
            PublisherTrust::from_protected_policy(&serde_json::to_vec(&bad).unwrap()).is_err(),
            "policy mutation {kind} must fail closed"
        );
    }
    let mut invalid_id = base.clone();
    let publisher = invalid_id["publishers"]
        .as_object_mut()
        .unwrap()
        .remove("rfem-publisher-v1")
        .unwrap();
    invalid_id["publishers"]["../publisher"] = publisher;
    assert!(
        PublisherTrust::from_protected_policy(&serde_json::to_vec(&invalid_id).unwrap()).is_err()
    );
    let mut oversized = base.clone();
    for index in 0..63 {
        oversized["publishers"][format!("test-publisher-{index}")] =
            base["publishers"]["rfem-publisher-v1"].clone();
    }
    assert!(
        PublisherTrust::from_protected_policy(&serde_json::to_vec(&oversized).unwrap()).is_err()
    );
}

#[test]
fn signature_covers_optional_rhino_native_identity_and_digests() {
    let signing = SigningKey::from_bytes(&[7; 32]);
    let trust =
        PublisherTrust::new([(String::from("test-key"), signing.verifying_key().to_bytes())]);
    let mut release = SignedReleaseV1 {
        release: ReleaseManifestV1::decode(
            &serde_json::to_vec(&rhino_release::release()).unwrap(),
        )
        .unwrap(),
        archive: ArchiveV1 {
            url: "https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-rhino-v0.1.0/rhino-0.1.0-windows-x86_64.zip".into(),
            byte_length: 100,
            sha256: format!("sha256:{}", "2".repeat(64)),
        },
        publisher_key_id: "test-key".into(),
        not_before: 100,
        expires_at: 200,
        revoked: false,
        signature: String::new(),
    };
    release.signature = signing
        .sign(&release.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();

    assert!(trust.verify(&release, 150, None).is_ok());
    let mut changed = release.clone();
    changed.release.native.as_mut().unwrap().sha256 = format!("sha256:{}", "3".repeat(64));
    assert_eq!(
        trust.verify(&changed, 150, None).err(),
        Some(PluginError::UntrustedRelease)
    );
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
    use desktop_core::plugins::host::catalog::CatalogV1;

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
fn python_rhino_signer_fixture_verifies_with_the_rust_publisher_contract() {
    use desktop_core::plugins::host::catalog::CatalogV1;

    let catalog = CatalogV1::decode(include_bytes!(
        "fixtures/plugins/python-release-signer.json"
    ))
    .unwrap();
    let signing_key = SigningKey::from_bytes(&[7; 32]);
    let trust = PublisherTrust::new([(
        String::from("rhino-publisher-v1"),
        signing_key.verifying_key().to_bytes(),
    )]);
    let release = catalog.releases.first().unwrap();

    assert_eq!(release.release.package_id, "rhino");
    assert!(trust.verify(release, 1_700_000_001, None).is_ok());
}

#[test]
fn production_policy_accepts_only_current_publisher_roots_and_rejects_retired_receipts() {
    let policy: serde_json::Value = serde_json::from_slice(include_bytes!(
        "../resources/plugins/publisher-trust.v1.json"
    ))
    .unwrap();
    let publishers = policy["publishers"].as_object().unwrap();
    assert_eq!(
        publishers.keys().map(String::as_str).collect::<Vec<_>>(),
        vec!["rfem-publisher-v1", "rhino-publisher-v1"]
    );
    assert!(publishers
        .values()
        .all(|publisher| publisher.get("previousPublicKeys").is_none()));
    let trust = PublisherTrust::production();
    for bytes in [
        include_bytes!("fixtures/plugins/publisher-current.rfem.json").as_slice(),
        include_bytes!("fixtures/plugins/publisher-current.rhino.json").as_slice(),
    ] {
        let receipt: SignedReleaseV1 = serde_json::from_slice(bytes).unwrap();
        assert!(trust.verify(&receipt, receipt.not_before + 1, None).is_ok());
        let mut other_publisher = receipt.clone();
        other_publisher.publisher_key_id = if receipt.release.package_id == "rhino" {
            "rfem-publisher-v1"
        } else {
            "rhino-publisher-v1"
        }
        .into();
        assert_eq!(
            trust
                .verify(&other_publisher, other_publisher.not_before + 1, None)
                .err(),
            Some(PluginError::UntrustedRelease)
        );
        let mut old_id = receipt.clone();
        old_id.publisher_key_id = "publisher-v1".into();
        assert_eq!(
            trust.verify(&old_id, old_id.not_before + 1, None).err(),
            Some(PluginError::UntrustedRelease)
        );
    }
    let retired: Vec<SignedReleaseV1> = serde_json::from_slice(include_bytes!(
        "fixtures/plugins/publisher-retired.receipts.json"
    ))
    .unwrap();
    for receipt in retired {
        let expected = if receipt.publisher_key_id == "publisher-v1" {
            PluginError::UntrustedRelease
        } else {
            PluginError::InvalidContract
        };
        assert_eq!(
            trust.verify(&receipt, receipt.not_before + 1, None).err(),
            Some(expected)
        );
    }
    let mut unsupported = policy;
    unsupported["publishers"]["rhino-publisher-v1"]["previousPublicKeys"] = serde_json::json!([]);
    assert!(
        PublisherTrust::from_protected_policy(&serde_json::to_vec(&unsupported).unwrap()).is_err()
    );
}

#[test]
fn retired_bundled_catalog_cannot_discover_or_install_old_releases() {
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"));
    assert!(!root.join("resources/plugins/catalog.v1.json").exists());
    let config: serde_json::Value =
        serde_json::from_slice(&std::fs::read(root.join("tauri.conf.json")).unwrap()).unwrap();
    assert!(config["bundle"]["resources"]
        .as_array()
        .is_none_or(|resources| !resources
            .iter()
            .any(|path| path == "resources/plugins/catalog.v1.json")));
}
