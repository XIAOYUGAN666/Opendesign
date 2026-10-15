use desktop_core::plugins::dlubal_rfem::software::{assess, Compatibility, SoftwareEvidence};

fn evidence() -> SoftwareEvidence {
    SoftwareEvidence {
        registry_identity: "local-machine/64/RFEM/6.14".into(),
        canonical_executable: "D:/RFEM/bin/RFEM6.exe".into(),
        registry_version: "6.14.0013.249".into(),
        file_version: "6.14.0013.249".into(),
        product_version: "6.14.0013.249".into(),
        architecture: "x86_64".into(),
        executable_digest: format!("sha256:{}", "a".repeat(64)),
        trusted_publisher: true,
    }
}

#[test]
fn detected_rfem_software_matches_the_signed_release_requirement() {
    use desktop_core::plugins::{
        dlubal_rfem::Package,
        host::{catalog::CatalogV1, trust::PublisherTrust},
    };
    let catalog: CatalogV1 =
        serde_json::from_slice(include_bytes!("../resources/plugins/catalog.v1.json")).unwrap();
    let signed = catalog
        .releases
        .iter()
        .find(|release| release.release.package_id == Package::ID)
        .expect("the existing signed RFEM release is the software requirement authority");
    let verified = PublisherTrust::production()
        .verify(signed, signed.not_before + 1, None)
        .expect("verify the release at its recorded validity window");
    let release = verified.manifest();
    let detected = assess(&evidence(), &[7; 32]);
    assert_eq!(detected.compatibility, Compatibility::Compatible);
    assert_eq!(
        detected.product, release.software.product,
        "compatible detection must satisfy the product requirement used by Host admission"
    );
    assert_eq!(detected.architecture, release.platform.architecture);
    assert!(release
        .software
        .supported_builds
        .contains(&detected.exact_build));
}

#[test]
fn exact_build_signature_and_architecture_are_required_and_private() {
    let value = evidence();
    let result = assess(&value, &[7; 32]);
    assert_eq!(result.compatibility, Compatibility::Compatible);
    assert_eq!(result.safe_identity.len(), 35);
    let json = serde_json::to_string(&result).unwrap();
    assert!(!json.contains("D:/"));
    assert!(!json.contains("local-machine"));
    assert_ne!(result.safe_identity, assess(&value, &[8; 32]).safe_identity);
    for field in 0..5 {
        let mut value = evidence();
        match field {
            0 => value.file_version = "6.14.0013.250".into(),
            1 => value.registry_version = "6.14.0014.249".into(),
            2 => value.product_version = "6.14.0014.249".into(),
            3 => value.architecture = "x86".into(),
            _ => value.trusted_publisher = false,
        }
        assert_ne!(
            assess(&value, &[7; 32]).compatibility,
            Compatibility::Compatible
        );
    }
}

#[test]
fn replacement_and_build_upgrade_change_safe_identity() {
    let value = evidence();
    let first = assess(&value, &[7; 32]);
    let mut changed = evidence();
    changed.canonical_executable = "D:/replacement/RFEM6.exe".into();
    assert_ne!(
        first.safe_identity,
        assess(&changed, &[7; 32]).safe_identity
    );
    changed = evidence();
    changed.executable_digest = format!("sha256:{}", "b".repeat(64));
    assert_ne!(
        first.safe_identity,
        assess(&changed, &[7; 32]).safe_identity
    );
}

#[cfg(windows)]
#[test]
#[ignore = "read-only native RFEM installation and Authenticode detection"]
fn native_rfem_detection_returns_only_safe_public_evidence() {
    let values = desktop_core::plugins::dlubal_rfem::software::detect(&[7; 32]).unwrap();
    assert!(
        !values.is_empty(),
        "RFEM installation required for this opt-in check"
    );
    assert!(values
        .iter()
        .any(|value| value.compatibility == Compatibility::Compatible));
    let json = serde_json::to_string(&values).unwrap();
    assert!(!json.contains("InstallDirectory"));
    assert!(!json.contains(":\\\\"));
}
