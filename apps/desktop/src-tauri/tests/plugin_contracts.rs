use desktop_core::plugins::{
    commands::InstallRequest,
    dlubal_rfem::Package as DlubalRfemPackage,
    host::types::{Compatibility, ReleaseManifestV1, SoftwareIdentityV1},
    manager::PluginViewV1,
    presentation::presentation_for,
};
use serde_json::json;

#[test]
fn active_generic_intents_reject_unsafe_identities_revisions_and_extra_authority() {
    use desktop_core::plugins::commands::{
        InstallPluginRequestV3, RetryPluginRequestV2, SetPluginEnabledRequestV1,
        UninstallPluginRequestV2,
    };
    fn check<T: serde::de::DeserializeOwned>(valid: serde_json::Value) {
        assert!(serde_json::from_value::<T>(valid.clone()).is_ok());
        for (field, value) in [
            ("packageId", json!("../other")),
            ("expectedRevision", json!(0)),
            ("expectedRevision", json!(9007199254740992_u64)),
            ("requestId", json!(uuid::Uuid::nil())),
            ("command", json!("client supplied")),
            ("url", json!("https://untrusted.invalid")),
            ("softwarePath", json!("private")),
        ] {
            let mut invalid = valid.clone();
            invalid[field] = value;
            assert!(serde_json::from_value::<T>(invalid).is_err(), "{field}");
        }
    }
    let intent = json!({"packageId":"fixture-engineering","expectedRevision":1,"requestId":uuid::Uuid::new_v4()});
    check::<InstallPluginRequestV3>(intent.clone());
    check::<RetryPluginRequestV2>(intent.clone());
    check::<UninstallPluginRequestV2>(intent.clone());
    let mut enabled = intent;
    enabled["enabled"] = json!(false);
    check::<SetPluginEnabledRequestV1>(enabled);
}

#[test]
fn v3_operation_events_preserve_generic_uninstall_and_purge() {
    use desktop_core::plugins::operation::{PluginOperationV2, PluginOperationV3};
    for kind in ["uninstall", "purge"] {
        let input = json!({
            "schemaVersion":3,"operationId":uuid::Uuid::new_v4(),"packageId":"fixture-engineering",
            "kind":kind,"state":"succeeded","stage":"completed","revision":5,
            "bytesCompleted":null,"bytesTotal":null,"cancelRequested":false,"canCancel":false,
            "startedAtMs":1,"updatedAtMs":2,"error":null
        });
        let operation: PluginOperationV3 = serde_json::from_value(input.clone()).unwrap();
        assert!(PluginOperationV2::try_from(operation.clone()).is_err());
        assert_eq!(serde_json::to_value(operation).unwrap(), input);
    }
}

#[test]
fn private_control_boundary_rejects_owner_integer_bounds() {
    use desktop_core::plugins::host::agent_contract_generated::{
        HostSnapshotV2, PluginResourceReferenceV2,
    };
    use desktop_core::plugins::host::agent_contract_validation::{
        decode_private_control, encode_private_control,
    };
    let invalid = json!({"schemaVersion":2, "hostGeneration":"00000000-0000-0000-0000-000000000001", "revision":9007199254740992_u64, "leaseTtlSeconds":30, "connectors":[],"installations":[],"executionObservations":[]});
    assert!(
        decode_private_control::<HostSnapshotV2>(&serde_json::to_vec(&invalid).unwrap()).is_err()
    );
    let raw: HostSnapshotV2 = serde_json::from_value(invalid).unwrap();
    assert!(encode_private_control(&raw).is_err());
    let invalid = json!({"identity":{"sourceIdentity":"github:XIAOYUGAN666/opendesign-plugins","packageId":"dlubal-rfem"}, "pluginVersion":"0.1.0", "artifactVariantId":"windows-x86_64", "providerBuildId":format!("sha256:{}", "a".repeat(64)), "toolCatalogDigest":format!("sha256:{}", "b".repeat(64)), "configurationRevision":1, "resourceRevision":1, "secretRevision":-1});
    assert!(decode_private_control::<PluginResourceReferenceV2>(
        &serde_json::to_vec(&invalid).unwrap()
    )
    .is_err());
    let raw: PluginResourceReferenceV2 = serde_json::from_value(invalid.clone()).unwrap();
    assert!(encode_private_control(&raw).is_err());
    let mut valid = invalid;
    valid["secretRevision"] = json!(0);
    for field in [
        "configurationRevision",
        "resourceRevision",
        "secretRevision",
    ] {
        for bad in [
            json!(-1),
            json!(9007199254740992_u64),
            json!(true),
            json!("1"),
            json!(1.5),
        ] {
            let mut value = valid.clone();
            value[field] = bad;
            assert!(
                decode_private_control::<PluginResourceReferenceV2>(
                    &serde_json::to_vec(&value).unwrap()
                )
                .is_err(),
                "{field}"
            );
        }
        let mut maximum = valid.clone();
        maximum[field] = json!(9007199254740991_u64);
        assert!(
            decode_private_control::<PluginResourceReferenceV2>(
                &serde_json::to_vec(&maximum).unwrap()
            )
            .is_ok(),
            "{field}"
        );
    }
    let error = decode_private_control::<PluginResourceReferenceV2>(
        b"{\"secretRevision\":\"PRIVATE_MARKER\"}",
    )
    .err()
    .unwrap();
    assert!(!format!("{error:?} {error}").contains("PRIVATE_MARKER"));
}

#[test]
fn private_control_codec_uses_owner_byte_limits_and_preserves_utf8() {
    use desktop_core::plugins::host::agent_contract_generated::{
        HostSnapshotV2, InstalledPluginPublicationV1,
    };
    use desktop_core::plugins::host::agent_contract_validation::{
        decode_private_control, encode_private_control,
    };
    let input = json!({"schemaVersion":2,"hostGeneration":"00000000-0000-0000-0000-000000000001","revision":1,"leaseTtlSeconds":30,"connectors":[],"installations":[],"executionObservations":[]});
    let mut bytes = serde_json::to_vec(&input).unwrap();
    let owner: serde_json::Value = serde_json::from_slice(include_bytes!(
        "../resources/plugins/schemas/agent-control.schema.json"
    ))
    .unwrap();
    let limit = owner["$defs"]["HostSnapshotV2"]["x-body-limit"]
        .as_u64()
        .unwrap() as usize;
    assert_eq!(limit, 64 * 1024);
    bytes.resize(limit, b' ');
    let value = decode_private_control::<HostSnapshotV2>(&bytes).unwrap();
    assert_eq!(
        serde_json::from_slice::<serde_json::Value>(&encode_private_control(&value).unwrap())
            .unwrap(),
        input
    );
    bytes.push(b' ');
    assert!(decode_private_control::<HostSnapshotV2>(&bytes).is_err());
    assert_eq!(
        owner["$defs"]["InstalledPluginPublicationV1"]["x-body-limit"],
        // The owner adds one fixed semantic fingerprint JSON field per bounded tool.
        json!(4 * 1024 * 1024 + 1024 * (b",\"semanticFingerprint\":\"sha256:".len() + 64 + 1))
    );
    let resource = json!({"identity":{"sourceIdentity":"github:XIAOYUGAN666/opendesign-plugins","packageId":"dlubal-rfem"},"pluginVersion":"0.1.0","artifactVariantId":"windows-x86_64","providerBuildId":format!("sha256:{}","a".repeat(64)),"toolCatalogDigest":format!("sha256:{}","b".repeat(64)),"configurationRevision":1,"resourceRevision":1,"secretRevision":0});
    let mut publication = resource.clone();
    publication["schemaVersion"] = json!(1);
    publication["configuration"] = json!({"schemaVersion":1,"packageId":"dlubal-rfem","revision":1,"effectiveResourceRevision":1,"pendingApply":false,"configurationSchema":{},"ordinarySchema":{},"values":{},"secretSlots":[]});
    publication["tools"] = json!([]);
    let publication_limit = owner["$defs"]["InstalledPluginPublicationV1"]["x-body-limit"]
        .as_u64()
        .unwrap() as usize;
    let mut publication_bytes = serde_json::to_vec(&publication).unwrap();
    publication_bytes.resize(publication_limit, b' ');
    assert!(decode_private_control::<InstalledPluginPublicationV1>(&publication_bytes).is_ok());
    publication_bytes.push(b' ');
    assert!(decode_private_control::<InstalledPluginPublicationV1>(&publication_bytes).is_err());
    publication["configuration"]["configurationSchema"] =
        json!({"description":"x".repeat(publication_limit)});
    let unchecked: InstalledPluginPublicationV1 = serde_json::from_value(publication).unwrap();
    assert!(encode_private_control(&unchecked).is_err());
    let mut connector = resource.clone();
    connector["connectorInstanceId"] = json!(format!("ci_{}", "c".repeat(32)));
    connector["generation"] = json!(1);
    connector["url"] = json!("http://127.0.0.1:45823/mcp");
    connector["bearerToken"] = json!("z".repeat(64));
    connector["softwareIdentity"] = json!(format!("si_{}", "d".repeat(32)));
    connector["connectionState"] = json!("storedUnverified");
    for (characters, accepted) in [(11000, true), (22000, false)] {
        connector["ordinaryConfiguration"] = json!({"label":"汉".repeat(characters)});
        let mut unicode = input.clone();
        unicode["connectors"] = json!([connector.clone()]);
        unicode["installations"] = json!([{"resource":resource,"enabled":true,"generation":1}]);
        unicode["executionObservations"] = json!([{"resource":resource,"generation":1,"sequence":0,"state":"unknown","ageMilliseconds":5000}]);
        let bytes = serde_json::to_vec(&unicode).unwrap();
        assert_eq!(bytes.len() <= limit, accepted);
        assert_eq!(
            decode_private_control::<HostSnapshotV2>(&bytes).is_ok(),
            accepted
        );
        let unchecked: HostSnapshotV2 = serde_json::from_value(unicode.clone()).unwrap();
        let encoded = encode_private_control(&unchecked);
        assert_eq!(encoded.is_ok(), accepted);
        if accepted {
            assert_eq!(
                serde_json::from_slice::<serde_json::Value>(&encoded.unwrap()).unwrap(),
                unicode
            );
        }
    }
}

#[test]
fn generated_agent_password_type_redacts_debug_and_round_trips_private_transport() {
    use desktop_core::plugins::host::agent_contract_generated::ConnectorDescriptorV2;
    let input = json!({
        "identity": {"sourceIdentity":"github:XIAOYUGAN666/opendesign-plugins", "packageId":"dlubal-rfem"},
        "pluginVersion":"0.1.0", "artifactVariantId":"windows-x86_64",
        "providerBuildId":format!("sha256:{}", "a".repeat(64)),
        "toolCatalogDigest":format!("sha256:{}", "b".repeat(64)),
        "configurationRevision":1, "resourceRevision":1, "secretRevision":1,
        "connectorInstanceId":format!("ci_{}", "c".repeat(32)), "generation":1,
        "url":"http://127.0.0.1:45823/mcp", "bearerToken":"PRIVATE_MARKER_GENERATION_BEARER_ONLY_123456789",
        "softwareIdentity":format!("si_{}", "d".repeat(32)),
        "connectionState":"storedUnverified", "ordinaryConfiguration":{"units":"mm"}
    });
    let parsed: ConnectorDescriptorV2 = serde_json::from_value(input.clone()).unwrap();
    assert!(!format!("{parsed:?}").contains("PRIVATE_MARKER"));
    assert_eq!(serde_json::to_value(parsed).unwrap(), input);
    let mut empty = input.clone();
    empty["ordinaryConfiguration"] = json!({});
    let parsed: ConnectorDescriptorV2 = serde_json::from_value(empty).unwrap();
    let serialized = serde_json::to_value(parsed).unwrap();
    let parsed_again: ConnectorDescriptorV2 = serde_json::from_value(serialized).unwrap();
    assert!(parsed_again.ordinary_configuration.is_empty());
    let mut invalid = input;
    invalid["authority"] = json!("host");
    assert!(serde_json::from_value::<ConnectorDescriptorV2>(invalid).is_err());
}

#[test]
fn generated_literals_reject_other_versions_and_sources() {
    use desktop_core::plugins::host::agent_contract_generated::{HostSnapshotV2, PluginIdentityV2};
    let snapshot = json!({"schemaVersion":2, "hostGeneration":"00000000-0000-0000-0000-000000000001", "revision":1, "leaseTtlSeconds":30, "connectors":[],"installations":[],"executionObservations":[]});
    assert!(serde_json::from_value::<HostSnapshotV2>(snapshot.clone()).is_ok());
    for version in [json!(1), json!(3), json!(true), json!("2")] {
        let mut invalid = snapshot.clone();
        invalid["schemaVersion"] = version;
        assert!(serde_json::from_value::<HostSnapshotV2>(invalid).is_err());
    }
    assert!(serde_json::from_value::<PluginIdentityV2>(
        json!({"sourceIdentity":"github:attacker/repo", "packageId":"dlubal-rfem"})
    )
    .is_err());
}

#[test]
fn agent_consumer_schema_preserves_exact_owner_revisions_and_readonly_intent() {
    use desktop_core::plugins::host::agent_contract_generated::RfemDiagnosticV2;
    let input = json!({"operationId":"00000000-0000-0000-0000-000000000001", "expectedGeneration":1, "expectedRevision":1, "expectedSecretRevision":1, "expectedResourceRevision":1, "kind":"applicationInfo"});
    let parsed: RfemDiagnosticV2 = serde_json::from_value(input.clone()).unwrap();
    assert_eq!(serde_json::to_value(parsed).unwrap(), input);
    let mut invalid = input;
    invalid["kind"] = json!("health");
    assert!(serde_json::from_value::<RfemDiagnosticV2>(invalid).is_err());
}

#[test]
fn private_codec_enforces_host_generated_revision_bounds() {
    use desktop_core::plugins::host::agent_contract_generated::{
        PluginConfigurationV1, SecretSlotStatusV1,
    };
    use desktop_core::plugins::host::agent_contract_validation::{
        decode_private_control, encode_private_control,
    };
    let config = json!({"schemaVersion":1,"packageId":"dlubal-rfem","revision":0,"effectiveResourceRevision":0,"pendingApply":false,"configurationSchema":{},"ordinarySchema":{},"values":{},"secretSlots":[]});
    let slot = json!({"componentId":"dlubal-rfem","configured":false,"fieldId":"dlubal-api-key","requiredForEngineering":true,"revision":0,"status":"missingSecret"});
    for revision in [json!(0), json!(9007199254740991_u64)] {
        let mut value = config.clone();
        value["revision"] = revision.clone();
        assert!(decode_private_control::<PluginConfigurationV1>(
            &serde_json::to_vec(&value).unwrap()
        )
        .is_ok());
        let mut value = slot.clone();
        value["revision"] = revision;
        assert!(
            decode_private_control::<SecretSlotStatusV1>(&serde_json::to_vec(&value).unwrap())
                .is_ok()
        );
    }
    for revision in [
        json!(-1),
        json!(9007199254740992_u64),
        json!(true),
        json!("1"),
    ] {
        let mut value = config.clone();
        value["revision"] = revision.clone();
        assert!(decode_private_control::<PluginConfigurationV1>(
            &serde_json::to_vec(&value).unwrap()
        )
        .is_err());
        let mut value = slot.clone();
        value["revision"] = revision;
        assert!(
            decode_private_control::<SecretSlotStatusV1>(&serde_json::to_vec(&value).unwrap())
                .is_err()
        );
    }
    let mut unchecked = slot;
    unchecked["revision"] = json!(9007199254740992_u64);
    let raw: SecretSlotStatusV1 = serde_json::from_value(unchecked).unwrap();
    assert!(encode_private_control(&raw).is_err());
}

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
#[test]
fn generic_host_contract_accepts_third_identity_without_client_execution_fields() {
    let schema = serde_json::to_value(schemars::schema_for!(
        desktop_core::plugins::commands::HostContractV3
    ))
    .unwrap();
    let definitions = schema["$defs"].as_object().unwrap();
    for name in [
        "InstallPluginRequestV3",
        "PluginOperationV3",
        "SetPluginEnabledRequestV1",
        "SetPluginSecretRequestV1",
        "DeletePluginSecretRequestV1",
        "UpdatePluginRequestV1",
        "UninstallPluginRequestV2",
        "PurgePluginRequestV1",
        "RetryPluginRequestV2",
        "PluginLifecycleHintV2",
    ] {
        assert!(
            definitions.contains_key(name),
            "missing generic owner contract: {name}"
        );
    }
    let install = &definitions["InstallPluginRequestV3"];
    assert_eq!(install["additionalProperties"], false);
    for forbidden in [
        "url",
        "downloadUrl",
        "command",
        "softwarePath",
        "tool",
        "sdkParameters",
    ] {
        assert!(install["properties"].get(forbidden).is_none());
    }
    assert!(definitions["PluginOperationV3"]["properties"]["packageId"]
        .get("enum")
        .is_none());
    use desktop_core::plugins::commands::InstallPluginRequestV3;
    let payload = serde_json::json!({"packageId":"fixture-engineering", "expectedRevision":1, "requestId":uuid::Uuid::new_v4()});
    assert_eq!(
        serde_json::from_value::<InstallPluginRequestV3>(payload.clone())
            .unwrap()
            .package_id,
        "fixture-engineering"
    );
    for field in [
        "downloadUrl",
        "command",
        "softwarePath",
        "tool",
        "sdkParameters",
    ] {
        let mut forbidden = payload.clone();
        forbidden[field] = serde_json::json!("client supplied");
        assert!(serde_json::from_value::<InstallPluginRequestV3>(forbidden).is_err());
    }
    for identity in ["../other", "Fixture", "", "path/other"] {
        let mut invalid = payload.clone();
        invalid["packageId"] = serde_json::json!(identity);
        assert!(serde_json::from_value::<InstallPluginRequestV3>(invalid).is_err());
    }
    for revision in [0, desktop_core::plugins::host::types::MAX_REVISION + 1] {
        let mut invalid = payload.clone();
        invalid["expectedRevision"] = serde_json::json!(revision);
        assert!(serde_json::from_value::<InstallPluginRequestV3>(invalid).is_err());
    }
    let mut nil_request = payload;
    nil_request["requestId"] = serde_json::json!(uuid::Uuid::nil());
    assert!(serde_json::from_value::<InstallPluginRequestV3>(nil_request).is_err());
}

#[test]
fn standard_root_is_sufficient_for_generic_presentation_without_optional_extension() {
    use desktop_core::plugins::{
        host::manifest::parse_plugin_manifest, presentation::presentation_for_manifest,
    };
    let root = serde_json::json!({"$schema":"https://agent-plugins.org/schemas/1.0.0/plugin.schema.json", "name":"fixture-engineering", "version":"0.1.0", "description":"Root description", "author":{"name":"Root author"}});
    let manifest = parse_plugin_manifest(&serde_json::to_vec(&root).unwrap()).unwrap();
    let presentation = presentation_for_manifest(&manifest);
    assert_eq!(presentation.name, "fixture-engineering");
    assert_eq!(
        presentation.description.as_deref(),
        Some("Root description")
    );
    assert_eq!(presentation.author.as_deref(), Some("Root author"));
    assert_eq!(presentation.version.as_deref(), Some("0.1.0"));
    assert_eq!(presentation.category, "Engineering Design");
}

#[test]
fn generic_operation_registry_preserves_identity_revision_and_rejects_unsafe_records() {
    use desktop_core::plugins::operation::{
        OperationRegistry, OperationTarget, PluginOperationV2, PluginOperationV3,
    };
    use std::sync::{atomic::AtomicBool, Arc};
    let root = tempfile::tempdir().unwrap();
    let registry = OperationRegistry::open(root.path()).unwrap();
    let id = uuid::Uuid::new_v4();
    let request = uuid::Uuid::new_v4();
    let operation: PluginOperationV3 = serde_json::from_value(serde_json::json!({
        "schemaVersion":3, "operationId":id.to_string(), "packageId":"fixture-engineering",
        "kind":"install", "state":"queued", "stage":"queued", "revision":1,
        "bytesCompleted":null, "bytesTotal":null, "cancelRequested":false, "canCancel":true,
        "startedAtMs":1, "updatedAtMs":1, "error":null
    }))
    .unwrap();
    let target = OperationTarget {
        release_sequence: 1,
        plugin_version: semver::Version::new(0, 1, 0),
        archive_digest: format!("sha256:{}", "a".repeat(64)),
        request_id: Some(request.to_string()),
        expected_revision: Some(1),
        software_identity: None,
    };
    registry
        .create(
            operation.clone(),
            target.clone(),
            Arc::new(AtomicBool::new(false)),
        )
        .unwrap();
    let changed = registry.cancel_requested(&id.to_string()).unwrap();
    assert_eq!(changed.package_id, "fixture-engineering");
    assert_eq!(changed.revision, 2);
    assert!(PluginOperationV2::try_from(changed).is_err());
    let reopened = OperationRegistry::open(root.path()).unwrap();
    assert_eq!(
        reopened
            .find_request("fixture-engineering", &request.to_string(), 1, None)
            .unwrap()
            .unwrap()
            .operation_id,
        id.to_string()
    );
    let mut unsafe_record = operation;
    unsafe_record.operation_id = uuid::Uuid::new_v4().to_string();
    unsafe_record.package_id = "../other".into();
    assert_eq!(
        registry
            .create(unsafe_record, target, Arc::new(AtomicBool::new(false)))
            .unwrap_err(),
        desktop_core::plugins::host::types::PluginError::InvalidContract
    );
}

#[test]
fn generic_operation_readback_prefers_active_then_newest_start_with_deterministic_ties() {
    use desktop_core::plugins::operation::{OperationRegistry, OperationTarget, PluginOperationV3};
    use std::sync::{atomic::AtomicBool, Arc};
    let root = tempfile::tempdir().unwrap();
    let registry = OperationRegistry::open(root.path()).unwrap();
    let create = |id: u128, state: &str, start: u64, updated: u64, revision: u64| {
        let operation: PluginOperationV3 = serde_json::from_value(json!({
            "schemaVersion":3,"operationId":uuid::Uuid::from_u128(id),"packageId":"fixture-engineering",
            "kind":"install","state":state,"stage":if state == "running" {"queued"} else {"completed"},
            "revision":revision,"bytesCompleted":null,"bytesTotal":null,"cancelRequested":false,
            "canCancel":state == "running","startedAtMs":start,"updatedAtMs":updated,"error":null
        })).unwrap();
        registry
            .create(
                operation,
                OperationTarget {
                    release_sequence: 1,
                    plugin_version: semver::Version::new(0, 1, 0),
                    archive_digest: format!("sha256:{}", "a".repeat(64)),
                    request_id: None,
                    expected_revision: None,
                    software_identity: None,
                },
                Arc::new(AtomicBool::new(false)),
            )
            .unwrap();
    };
    // A late update to an older completed operation cannot mask the active operation.
    create(1, "running", 20, 20, 1);
    create(2, "succeeded", 10, 100, 50);
    assert_eq!(
        registry
            .latest_for_package("fixture-engineering")
            .unwrap()
            .unwrap()
            .operation_id,
        uuid::Uuid::from_u128(1).to_string()
    );
    // Once both complete, task start order remains authoritative over callback arrival time.
    registry
        .update(&uuid::Uuid::from_u128(1).to_string(), true, |op| {
            op.state = desktop_core::plugins::operation::PluginOperationStateV2::Succeeded;
            op.can_cancel = false;
        })
        .unwrap();
    create(3, "succeeded", 30, 30, 1);
    assert_eq!(
        registry
            .latest_for_package("fixture-engineering")
            .unwrap()
            .unwrap()
            .operation_id,
        uuid::Uuid::from_u128(3).to_string()
    );
    create(4, "succeeded", 30, 30, 1);
    assert_eq!(
        registry
            .latest_for_package("fixture-engineering")
            .unwrap()
            .unwrap()
            .operation_id,
        uuid::Uuid::from_u128(4).to_string()
    );
    let reopened = OperationRegistry::open(root.path()).unwrap();
    assert_eq!(
        reopened
            .latest_for_package("fixture-engineering")
            .unwrap()
            .unwrap()
            .operation_id,
        uuid::Uuid::from_u128(4).to_string()
    );
    assert!(reopened
        .latest_for_package("other-engineering")
        .unwrap()
        .is_none());
}
