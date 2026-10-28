use desktop_core::plugins::{
    dlubal_rfem::service_policy::allows_automatic_verification,
    host::{catalog::SignedReleaseV1, trust::PublisherTrust},
};

fn audited_receipt() -> SignedReleaseV1 {
    serde_json::from_slice(include_bytes!(
        "fixtures/plugins/publisher-current.rfem.json"
    ))
    .expect("audited RFEM release fixture")
}

#[test]
fn audited_signed_rfem_release_allows_service_verification() {
    let signed = audited_receipt();
    PublisherTrust::production()
        .verify(&signed, signed.not_before + 1, None)
        .expect("fixture has a trusted release signature");
    assert!(allows_automatic_verification(
        &signed.release,
        &signed.archive.sha256
    ));
}

#[test]
fn audited_rfem_012_release_allows_service_verification() {
    let signed: SignedReleaseV1 = serde_json::from_slice(include_bytes!(
        "fixtures/plugins/publisher-rfem-0.1.2.json"
    )).unwrap();
    PublisherTrust::production()
        .verify(&signed, signed.not_before + 1, None)
        .expect("official 0.1.2 receipt has a trusted signature");
    assert!(allows_automatic_verification(&signed.release, &signed.archive.sha256));
    assert!(!allows_automatic_verification(&signed.release, &format!("sha256:{}", "a".repeat(64))));
}

#[test]
fn changed_release_identity_never_allows_automatic_verification() {
    let signed = audited_receipt();
    let mut cases = Vec::new();
    let mut release = signed.release.clone();
    release.package_id = "other-plugin".into();
    cases.push(release);
    let mut release = signed.release.clone();
    release.plugin_version = "0.1.2".parse().unwrap();
    cases.push(release);
    let mut release = signed.release.clone();
    release.adapter.version = "2.14.14".into();
    cases.push(release);
    let mut release = signed.release.clone();
    release.provider_build_id = format!("sha256:{}", "a".repeat(64));
    cases.push(release);
    let mut release = signed.release.clone();
    release.files_digest = format!("sha256:{}", "b".repeat(64));
    cases.push(release);
    for changed in cases {
        assert!(!allows_automatic_verification(
            &changed,
            &signed.archive.sha256
        ));
    }
    assert!(!allows_automatic_verification(
        &signed.release,
        &format!("sha256:{}", "c".repeat(64))
    ));
}
