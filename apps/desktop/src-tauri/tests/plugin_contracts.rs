use desktop_core::plugins::{
    commands::InstallRequest,
    dlubal_rfem::Package as DlubalRfemPackage,
    host::types::{Compatibility, ReleaseManifestV1, SoftwareIdentityV1},
    manager::PluginViewV1,
    presentation::presentation_for,
};
use serde_json::json;

#[path = "fixtures/plugins/mod.rs"]
mod fixtures;
use fixtures::release;

#[test]
fn release_contract_round_trips_exactly_and_rejects_unknown_fields() {
    let value = release();
    let parsed = ReleaseManifestV1::decode(&serde_json::to_vec(&value).unwrap()).unwrap();
    assert_eq!(serde_json::to_value(parsed).unwrap(), value);
    let mut extra = value;
    extra["command"] = json!("powershell");
    assert!(ReleaseManifestV1::decode(&serde_json::to_vec(&extra).unwrap()).is_err());
}

#[test]
fn release_never_substitutes_an_incompatible_runtime_or_prerelease() {
    for (key, value) in [
        ("pluginVersion", json!("0.2.0-rc.1")),
        ("releaseSequence", json!(0)),
        ("entrypoint", json!("../../python.exe")),
        ("providerBuildId", json!("sha256:bad")),
        ("hostContract", json!({"min": 2, "max": 3})),
    ] {
        let mut changed = release();
        changed[key] = value;
        assert!(
            ReleaseManifestV1::decode(&serde_json::to_vec(&changed).unwrap()).is_err(),
            "{key}"
        );
    }
}

#[test]
fn install_request_is_package_tagged_and_only_rfem_accepts_a_software_selector() {
    let rfem = json!({
        "packageId": "dlubal-rfem",
        "requestId": "00000000-0000-0000-0000-000000000001",
        "expectedRevision": 1,
        "softwareIdentity": "si_0123456789abcdef0123456789abcdef"
    });
    assert!(serde_json::from_value::<InstallRequest>(rfem.clone()).is_ok());

    let mut missing_rfem_identity = rfem;
    missing_rfem_identity
        .as_object_mut()
        .unwrap()
        .remove("softwareIdentity");
    assert!(serde_json::from_value::<InstallRequest>(missing_rfem_identity).is_err());

    let rhino = json!({
        "packageId": "rhino",
        "requestId": "00000000-0000-0000-0000-000000000002",
        "expectedRevision": 1
    });
    assert!(serde_json::from_value::<InstallRequest>(rhino.clone()).is_ok());
    for (field, value) in [
        (
            "softwareIdentity",
            json!("si_0123456789abcdef0123456789abcdef"),
        ),
        ("path", json!("C:\\Users\\private\\Rhino.exe")),
        ("port", json!(45823)),
        ("processId", json!(4242)),
    ] {
        let mut unsafe_rhino = rhino.clone();
        unsafe_rhino[field] = value;
        assert!(
            serde_json::from_value::<InstallRequest>(unsafe_rhino).is_err(),
            "Rhino install request must reject {field}"
        );
    }
}

#[test]
fn plugin_detail_variants_reject_fields_owned_by_the_other_package() {
    let rfem = json!({
        "schemaVersion": 1,
        "packageId": "dlubal-rfem",
        "displayName": "Dlubal RFEM",
        "presentation": presentation_for("dlubal-rfem").unwrap(),
        "pluginVersion": null,
        "connectorInstanceId": null,
        "generation": null,
        "revision": 1,
        "operationId": null,
        "error": null,
        "detail": {
            "kind": "dlubalRfem",
            "softwareState": "notDetected",
            "installationState": "notInstalled",
            "processState": "stopped",
            "attachmentState": "detached",
            "credentialConfigured": false,
            "secretRevision": 0,
            "detectedSoftware": null
        }
    });
    let rhino = json!({
        "schemaVersion": 1,
        "packageId": "rhino",
        "displayName": "Rhino",
        "presentation": presentation_for("rhino").unwrap(),
        "pluginVersion": null,
        "connectorInstanceId": null,
        "generation": null,
        "revision": 1,
        "operationId": null,
        "error": null,
        "detail": {
            "kind": "rhino",
            "softwareState": "notDetected",
            "installationState": "notInstalled",
            "connectionState": "waitingForRhino",
            "providerState": "stopped",
            "attachmentState": "detached",
            "nativePackageVersion": null,
            "activationRequired": false,
            "ready": false
        }
    });

    assert!(serde_json::from_value::<PluginViewV1>(rfem.clone()).is_ok());
    assert!(serde_json::from_value::<PluginViewV1>(rhino.clone()).is_ok());

    let mut rfem_with_rhino_field = rfem;
    rfem_with_rhino_field["detail"]["connectionState"] = json!("waitingForRhino");
    assert!(serde_json::from_value::<PluginViewV1>(rfem_with_rhino_field).is_err());

    let mut rhino_with_rfem_field = rhino;
    rhino_with_rfem_field["detail"]["credentialConfigured"] = json!(false);
    assert!(serde_json::from_value::<PluginViewV1>(rhino_with_rfem_field).is_err());
}

#[test]
fn generic_host_accepts_valid_package_metadata_but_rfem_policy_rejects_incompatible_builds() {
    for (key, value) in [
        (
            "adapter",
            json!({"distribution":"dlubal.api", "version":"2.15.0"}),
        ),
        (
            "software",
            json!({"product":"dlubal-rfem", "major":6, "supportedBuilds":["6.14.0013.250"]}),
        ),
    ] {
        let mut changed = release();
        changed[key] = value;
        let generic = ReleaseManifestV1::decode(&serde_json::to_vec(&changed).unwrap())
            .expect("package-neutral Host must not enforce RFEM version policy");

        assert!(
            DlubalRfemPackage::validate_release(&generic).is_err(),
            "RFEM package policy must reject {key} changes"
        );
    }
}

#[test]
fn rfem_package_rejects_native_payloads_even_when_the_generic_host_accepts_them() {
    let mut value = release();
    value["components"] = json!([
        {"kind":"provider", "id":"dlubal-rfem"},
        {"kind":"native", "id":"test-native"}
    ]);
    value["native"] = json!({
        "packageId":"test-native",
        "version":"1.0.0",
        "relativePath":"native/test-native-1.0.0.yak",
        "sha256":format!("sha256:{}", "e".repeat(64)),
        "contractVersion":1,
        "contractDigest":format!("sha256:{}", "f".repeat(64)),
        "pluginId":"74a1e8f4-1134-4686-a3e5-ee8bf393dec9"
    });
    let generic = ReleaseManifestV1::decode(&serde_json::to_vec(&value).unwrap()).unwrap();

    assert!(DlubalRfemPackage::validate_release(&generic).is_err());
}

#[test]
fn shared_software_identity_contract_accepts_rhino_without_rfem_owner_types() {
    let rhino = SoftwareIdentityV1 {
        safe_identity: "si_0123456789abcdef0123456789abcdef".into(),
        display_name: "Rhino 8".into(),
        product: "rhino".into(),
        exact_build: "8.20.25198.12001".into(),
        architecture: "x86_64".into(),
        compatibility: Compatibility::Compatible,
    };

    assert_eq!(
        serde_json::to_value(rhino).unwrap(),
        json!({
            "safeIdentity":"si_0123456789abcdef0123456789abcdef",
            "displayName":"Rhino 8",
            "product":"rhino",
            "exactBuild":"8.20.25198.12001",
            "architecture":"x86_64",
            "compatibility":"compatible"
        })
    );
}

#[test]
fn rfem_manifest_round_trip_omits_native_and_keeps_production_signature_valid() {
    use desktop_core::plugins::host::{
        catalog::CatalogV1,
        trust::{canonical_bytes, PublisherTrust},
    };

    let catalog =
        CatalogV1::decode(include_bytes!("../resources/plugins/catalog.v1.json")).unwrap();
    let signed = catalog
        .select("dlubal-rfem", "0.1.0", "6.14.0013.249")
        .unwrap();
    let before = canonical_bytes(&signed.release).unwrap();
    let parsed = ReleaseManifestV1::decode(&before).unwrap();
    let after = canonical_bytes(&parsed).unwrap();

    assert_eq!(after, before);
    assert!(serde_json::to_value(&parsed)
        .unwrap()
        .get("native")
        .is_none());
    assert!(PublisherTrust::production()
        .verify(signed, signed.not_before + 1, None)
        .is_ok());
}
