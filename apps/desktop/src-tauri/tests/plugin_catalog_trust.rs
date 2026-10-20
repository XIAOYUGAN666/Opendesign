use desktop_core::plugins::host::{
    catalog::{ArchiveV1, SignedReleaseV1},
    trust::{canonical_bytes, PublisherTrust},
    types::{PluginError, ReleaseManifestV1},
};
use ed25519_dalek::{Signer, SigningKey};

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
fn protected_signer_id_migration_preserves_original_installation_and_update_authority() {
    use desktop_core::plugins::host::marketplace::InstallationAcceptanceV1;
    let rfem = SigningKey::from_bytes(&[7; 32]);
    let rhino = SigningKey::from_bytes(&[8; 32]);
    let encode = |key: &SigningKey| {
        key.verifying_key()
            .to_bytes()
            .iter()
            .map(|b| format!("{b:02x}"))
            .collect::<String>()
    };
    let publisher = |key: &SigningKey, package: &str| {
        serde_json::json!({
            "publicKey": encode(key), "scope": {
                "repositoryIdentity": "github:XIAOYUGAN666/opendesign-plugins",
                "releasePackages": [package], "marketplacePackages": []
            }
        })
    };
    let mut policy = serde_json::json!({"schemaVersion": 1, "publishers": {
        "publisher-v1": publisher(&rfem, "dlubal-rfem"),
        "rhino-publisher-v1": publisher(&rhino, "rhino")
    }});
    let initial =
        PublisherTrust::from_protected_policy(&serde_json::to_vec(&policy).unwrap()).unwrap();
    let (_, mut old) = signed();
    old.publisher_key_id = "publisher-v1".into();
    let resign = |release: &mut SignedReleaseV1| {
        release.signature = rfem
            .sign(&release.signing_bytes().unwrap())
            .to_bytes()
            .iter()
            .map(|b| format!("{b:02x}"))
            .collect();
    };
    resign(&mut old);
    let verified = initial.verify(&old, 150, None).unwrap();
    let acceptance = InstallationAcceptanceV1::accept(&verified, 150, "6.14.0013.249").unwrap();
    let original_bytes = canonical_bytes(&old).unwrap();

    // Reviewed protected policy only: same public key/scope, no downloaded alias.
    policy["publishers"]["rfem-publisher-v1"] = publisher(&rfem, "dlubal-rfem");
    let transition = PublisherTrust::from_protected_policy(&serde_json::to_vec(&policy).unwrap())
        .expect(
            "protected same-key identity migration must not require dropping the installed signer",
        );
    assert!(transition.verify_installed(&old, &acceptance).is_ok());
    let mut updated = old.clone();
    updated.publisher_key_id = "rfem-publisher-v1".into();
    assert!(
        transition.verify(&updated, 150, None).is_err(),
        "changing ID is signature tampering"
    );
    resign(&mut updated);
    assert!(
        initial.verify(&updated, 150, None).is_err(),
        "no new ID before protected Host update"
    );
    assert!(transition
        .verify(
            &updated,
            150,
            Some((old.release.release_sequence, &old.archive.sha256))
        )
        .is_ok());
    assert!(
        transition.verify_installed(&updated, &acceptance).is_err(),
        "old acceptance cannot authorize rewritten receipt"
    );
    assert_eq!(canonical_bytes(&old).unwrap(), original_bytes);

    // Removing the old entry while old acceptances remain would break settlement.
    policy["publishers"]
        .as_object_mut()
        .unwrap()
        .remove("publisher-v1");
    let final_policy =
        PublisherTrust::from_protected_policy(&serde_json::to_vec(&policy).unwrap()).unwrap();
    assert!(final_policy.verify_installed(&old, &acceptance).is_err());
    assert!(final_policy.verify(&updated, 150, None).is_ok());
    updated.release.package_id = "rhino".into();
    resign(&mut updated);
    assert!(
        transition.verify(&updated, 150, None).is_err(),
        "RFEM key never gains Rhino release scope"
    );
}

#[test]
fn protected_key_rotation_retains_old_receipt_under_the_same_signed_id() {
    use desktop_core::plugins::host::marketplace::InstallationAcceptanceV1;
    let old_key = SigningKey::from_bytes(&[7; 32]);
    let new_key = SigningKey::from_bytes(&[9; 32]);
    let hex = |key: &SigningKey| {
        key.verifying_key()
            .to_bytes()
            .iter()
            .map(|b| format!("{b:02x}"))
            .collect::<String>()
    };
    let policy = serde_json::json!({"schemaVersion": 1, "publishers": {
        "test-key": {"publicKey": hex(&new_key), "previousPublicKeys": [hex(&old_key)],
            "scope": {"repositoryIdentity": "github:XIAOYUGAN666/opendesign-plugins",
                "releasePackages": ["dlubal-rfem"], "marketplacePackages": []}}
    }});
    let (old_trust, old) = signed();
    let accepted = InstallationAcceptanceV1::accept(
        &old_trust.verify(&old, 150, None).unwrap(),
        150,
        "6.14.0013.249",
    )
    .unwrap();
    let rotated = PublisherTrust::from_protected_policy(&serde_json::to_vec(&policy).unwrap())
        .expect("protected previous verification key must preserve original receipts");
    assert!(rotated.verify_installed(&old, &accepted).is_ok());
    let mut new = old.clone();
    new.signature = new_key
        .sign(&new.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect();
    assert!(rotated.verify(&new, 150, None).is_ok());
    assert!(old_trust.verify(&new, 150, None).is_err());
    assert!(rotated.verify_installed(&new, &accepted).is_err());
    for previous in [
        serde_json::json!([hex(&new_key)]),
        serde_json::json!(["invalid"]),
        serde_json::json!([hex(&old_key), hex(&SigningKey::from_bytes(&[8; 32]))]),
    ] {
        let mut bad = policy.clone();
        bad["publishers"]["test-key"]["previousPublicKeys"] = previous;
        assert!(PublisherTrust::from_protected_policy(&serde_json::to_vec(&bad).unwrap()).is_err());
    }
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
fn compiled_publisher_policy_is_typed_closed_and_contains_both_existing_roots() {
    let raw = include_bytes!("../resources/plugins/publisher-trust.v1.json");
    assert!(PublisherTrust::from_protected_policy(raw).is_ok());
    let base: serde_json::Value = serde_json::from_slice(raw).unwrap();
    assert!(base["publishers"].get("publisher-v1").is_some());
    assert!(base["publishers"].get("rhino-publisher-v1").is_some());
    for kind in 0..5 {
        let mut bad = base.clone();
        match kind {
            0 => bad["publishers"] = serde_json::json!({}),
            1 => {
                bad["publishers"]["publisher-v1"]["scope"]["repositoryIdentity"] =
                    serde_json::json!("github:attacker/repo")
            }
            2 => bad["publishers"]["publisher-v1"]["publicKey"] = serde_json::json!("invalid"),
            3 => bad["publishers"]["publisher-v1"]["scope"]["unexpected"] = serde_json::json!(true),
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
        .remove("publisher-v1")
        .unwrap();
    invalid_id["publishers"]["../publisher"] = publisher;
    assert!(
        PublisherTrust::from_protected_policy(&serde_json::to_vec(&invalid_id).unwrap()).is_err()
    );
    let mut oversized = base.clone();
    for index in 0..63 {
        oversized["publishers"][format!("test-publisher-{index}")] =
            base["publishers"]["publisher-v1"].clone();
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
            url: "https://github.com/XIAOYUGAN666/opendesign-plugin-releases/releases/download/plugin-rhino-v0.1.0/rhino-0.1.0-windows-x86_64.zip".into(),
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
fn production_publisher_key_verifies_the_python_signer_contract() {
    use desktop_core::plugins::host::catalog::CatalogV1;

    let catalog =
        CatalogV1::decode(include_bytes!("../resources/plugins/catalog.v1.json")).unwrap();
    let release = catalog.releases.first().expect("production release");

    assert!(PublisherTrust::production()
        .verify(release, release.not_before + 1, None)
        .is_ok());
}

#[test]
fn bundled_catalog_selects_the_signed_rhino_update_without_losing_existing_releases() {
    use desktop_core::plugins::host::catalog::CatalogV1;

    let catalog =
        CatalogV1::decode(include_bytes!("../resources/plugins/catalog.v1.json")).unwrap();
    assert_eq!(catalog.releases.len(), 4);
    assert!(catalog
        .select("dlubal-rfem", "0.1.0", "6.14.0013.249")
        .is_ok());
    assert!(catalog.select("rhino", "0.1.0", "8.26.25349.19001").is_ok());
    let update = catalog.select_latest("rhino", "8.26.25349.19001").unwrap();
    assert_eq!(update.release.plugin_version.to_string(), "0.1.2");
    assert_eq!(update.release.release_sequence, 3);
    for release in &catalog.releases {
        assert!(PublisherTrust::production()
            .verify(release, release.not_before + 1, None)
            .is_ok());
    }
}

#[test]
fn production_rhino_publisher_key_verifies_its_fixed_signer_fixture() {
    use desktop_core::plugins::host::catalog::CatalogV1;

    let catalog = CatalogV1::decode(include_bytes!(
        "../../../backend/plugins/rhino/tests/fixtures/rhino_catalog_production_key_v1.json"
    ))
    .unwrap();
    let release = catalog.releases.first().expect("production Rhino fixture");

    assert_eq!(release.release.package_id, "rhino");
    assert_eq!(release.publisher_key_id, "rhino-publisher-v1");
    assert!(PublisherTrust::production()
        .verify(release, release.not_before + 1, None)
        .is_ok());
}

#[test]
fn package_owners_reject_each_others_production_publisher_key() {
    use desktop_core::plugins::{
        dlubal_rfem::Package as DlubalRfemPackage,
        host::{catalog::CatalogV1, types::PluginError},
        rhino::Package as RhinoPackage,
    };

    let rfem_catalog =
        CatalogV1::decode(include_bytes!("../resources/plugins/catalog.v1.json")).unwrap();
    let rfem = rfem_catalog
        .select("dlubal-rfem", "0.1.0", "6.14.0013.249")
        .unwrap();
    let rhino_catalog = CatalogV1::decode(include_bytes!(
        "../../../backend/plugins/rhino/tests/fixtures/rhino_catalog_production_key_v1.json"
    ))
    .unwrap();
    let rhino = rhino_catalog.releases.first().unwrap();

    assert!(DlubalRfemPackage::validate_signed_release(rfem).is_ok());
    assert!(RhinoPackage::validate_signed_release(rhino).is_ok());

    let mut rfem_signed_by_rhino_key = rfem.clone();
    rfem_signed_by_rhino_key.publisher_key_id = "rhino-publisher-v1".into();
    let mut rhino_signed_by_rfem_key = rhino.clone();
    rhino_signed_by_rfem_key.publisher_key_id = "publisher-v1".into();

    assert_eq!(
        DlubalRfemPackage::validate_signed_release(&rfem_signed_by_rhino_key).err(),
        Some(PluginError::UntrustedRelease)
    );
    assert_eq!(
        RhinoPackage::validate_signed_release(&rhino_signed_by_rfem_key).err(),
        Some(PluginError::UntrustedRelease)
    );
}

#[test]
fn package_asset_formatter_is_closed_and_preserves_both_registered_urls() {
    use desktop_core::plugins::{
        dlubal_rfem::Package as DlubalRfemPackage, rhino::Package as RhinoPackage,
    };

    let rfem =
        ReleaseManifestV1::decode(&serde_json::to_vec(&fixtures::release()).unwrap()).unwrap();
    let rhino =
        ReleaseManifestV1::decode(&serde_json::to_vec(&rhino_release::release()).unwrap()).unwrap();

    assert_eq!(
        DlubalRfemPackage::expected_asset_url(&rfem).unwrap(),
        "https://github.com/XIAOYUGAN666/opendesign-plugin-releases/releases/download/plugin-dlubal-rfem-v0.1.0/dlubal-rfem-0.1.0-windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13.zip"
    );
    assert_eq!(
        RhinoPackage::expected_asset_url(&rhino).unwrap(),
        "https://github.com/XIAOYUGAN666/rhino-mcp-releases/releases/download/plugin-rhino-v0.1.0/rhino-0.1.0-windows-x86_64.zip"
    );

    let mut unknown = rhino.clone();
    unknown.package_id = "unregistered".into();
    assert_eq!(
        RhinoPackage::expected_asset_url(&unknown),
        Err(PluginError::InvalidContract)
    );
    let mut unsafe_artifact = rhino;
    unsafe_artifact.artifact_variant_id = "../attacker".into();
    assert_eq!(
        RhinoPackage::expected_asset_url(&unsafe_artifact),
        Err(PluginError::InvalidContract)
    );
}

#[test]
fn python_rhino_signer_fixture_verifies_with_the_rust_publisher_contract() {
    use desktop_core::plugins::host::catalog::CatalogV1;

    let catalog = CatalogV1::decode(include_bytes!(
        "../../../backend/plugins/rhino/tests/fixtures/rhino_catalog_signer_v1.json"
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
#[ignore = "run only in the protected Rhino release workflow with downloaded publication assets"]
fn production_publisher_key_verifies_external_rhino_publication_assets() {
    use desktop_core::plugins::host::catalog::CatalogV1;
    use std::{fs, time::SystemTime};

    let catalog_path = std::env::var_os("RHINO_SIGNED_CATALOG_PATH")
        .expect("release workflow must set RHINO_SIGNED_CATALOG_PATH");
    let archive_path = std::env::var_os("RHINO_SIGNED_ARCHIVE_PATH")
        .expect("release workflow must set RHINO_SIGNED_ARCHIVE_PATH");
    let catalog = CatalogV1::decode(&fs::read(catalog_path).unwrap()).unwrap();
    assert_eq!(catalog.releases.len(), 1);
    let signed = catalog.releases.first().unwrap();
    assert_eq!(signed.release.package_id, "rhino");
    assert_eq!(
        signed.archive.url,
        desktop_core::plugins::rhino::Package::expected_asset_url(&signed.release).unwrap()
    );

    let archive = fs::read(archive_path).unwrap();
    assert_eq!(signed.archive.byte_length, archive.len() as u64);
    assert_eq!(
        signed.archive.sha256,
        desktop_core::plugins::host::trust::sha256(&archive)
    );

    let now = SystemTime::now()
        .duration_since(SystemTime::UNIX_EPOCH)
        .expect("system clock must be after Unix epoch")
        .as_secs();
    PublisherTrust::production()
        .verify(signed, now, None)
        .unwrap();
}
