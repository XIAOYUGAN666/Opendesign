use desktop_core::plugins::host::{
    manifest::{derive_configuration_rules, parse_plugin_manifest, validate_configuration},
    types::{PluginError, ReleaseManifestV1, SecretSlotV1},
};
use serde_json::{json, Value};

fn root() -> Value {
    json!({"$schema":"https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name":"dlubal-rfem", "version":"0.1.0", "description":"RFEM tools",
        "author":{"name":"OpenDesign team"}})
}

fn native() -> Value {
    json!({"protocolVersion":1,"platform":{"os":"windows","architecture":"x86_64"},
        "hostContract":{"min":1,"max":1},"agentContract":{"min":1,"max":1},
        "startupEnvelopeVersion":3,"routine":{"kind":"managed-connector","version":1},
        "entrypoint":"runtime/python/python.exe","module":"dlubal_rfem_mcp.managed_bootstrap",
        "components":[{"kind":"connector","id":"dlubal-rfem"}],
        "mcp":{"transport":"streamable-http","path":"/mcp"},
        "software":{"product":"dlubal-rfem","major":6,"supportedBuilds":["6.14.0013.249"]},
        "adapter":{"distribution":"dlubal.api","version":"2.14.13"},
        "configurationSchemaVersion":1,"configurationSchemaPath":"configuration.schema.json",
        "secretSlots":[{"fieldId":"dlubal-api-key","componentId":"dlubal-rfem"}]})
}

fn parse(
    value: &Value,
) -> Result<desktop_core::plugins::host::manifest::VerifiedPluginManifest, PluginError> {
    parse_plugin_manifest(&serde_json::to_vec(value).unwrap())
}

fn schema() -> Value {
    json!({"type":"object","additionalProperties":false,"required":["dlubal-api-key"],
        "properties":{"dlubal-api-key":{"type":"string","format":"password","writeOnly":true,
            "minLength":1,"maxLength":4096}}})
}

fn slots() -> Vec<SecretSlotV1> {
    vec![SecretSlotV1 {
        field_id: "dlubal-api-key".into(),
        component_id: "dlubal-rfem".into(),
    }]
}

#[test]
fn test_standard_root_without_codex_extension() {
    let without = parse(&root()).unwrap();
    let mut with = root();
    with["extensions"] = json!({"com.openai":{"interface":{"displayName":"Different label"}}});
    assert_eq!(parse(&with).unwrap().identity, without.identity);
    let minimal = json!({"$schema":"https://agent-plugins.org/schemas/1.0.0/plugin.schema.json","name":"portable"});
    assert!(parse(&minimal).unwrap().native.is_none());
    with["skills"] = json!([]);
    let ignored = parse(&with).unwrap();
    assert_eq!(ignored.ignored_root_fields, ["skills"]);
    assert!(ignored.native.is_none());
}

#[test]
fn test_unknown_required_native_protocol_rejected() {
    let mut manifest = root();
    manifest["extensions"] = json!({"io.github.xiaoyugan666.native":native()});
    assert!(parse(&manifest).unwrap().native.is_some());
    manifest["extensions"]["io.github.xiaoyugan666.native"]["protocolVersion"] = json!(2);
    assert!(parse(&manifest).is_err());
    manifest["extensions"] = json!({"com.example.unknown":native()});
    assert!(parse(&manifest).unwrap().native.is_none());
}

#[test]
fn test_manifest_receipt_identity_must_match() {
    let mut value = root();
    value["extensions"] = json!({"io.github.xiaoyugan666.native":native()});
    let manifest = parse(&value).unwrap();
    let mut release = native();
    release.as_object_mut().unwrap().remove("protocolVersion");
    release.as_object_mut().unwrap().remove("routine");
    release
        .as_object_mut()
        .unwrap()
        .remove("configurationSchemaPath");
    release.as_object_mut().unwrap().remove("secretSlots");
    let digest = format!("sha256:{}", "a".repeat(64));
    for field in [
        "connectorBuildId",
        "toolCatalogDigest",
        "filesDigest",
        "sbomDigest",
    ] {
        release[field] = json!(digest);
    }
    release["manifestSchemaVersion"] = json!(1);
    release["packageId"] = json!("dlubal-rfem");
    release["pluginVersion"] = json!("0.1.0");
    release["releaseSequence"] = json!(1);
    release["artifactVariantId"] = json!("windows-x86_64");
    let mut release: ReleaseManifestV1 = serde_json::from_value(release).unwrap();
    assert!(manifest.verify_receipt(&release).is_ok());
    let mut noncanonical = value.clone();
    noncanonical["skills"] = json!(["untrusted-value"]);
    assert!(parse(&noncanonical)
        .unwrap()
        .verify_receipt(&release)
        .is_err());
    release.package_id = "rhino".into();
    assert!(manifest.verify_receipt(&release).is_err());
    release.package_id = "dlubal-rfem".into();
    release.plugin_version = "0.2.0".parse().unwrap();
    assert!(manifest.verify_receipt(&release).is_err());
}

#[test]
fn signed_release_schema_accepts_the_immutable_historical_build_field() {
    let schema = serde_json::to_value(schemars::schema_for!(ReleaseManifestV1)).unwrap();
    let properties = schema["properties"].as_object().unwrap();
    assert!(properties.contains_key("connectorBuildId"));
    assert!(properties.contains_key("providerBuildId"));
    assert!(!schema["required"]
        .as_array()
        .unwrap()
        .iter()
        .any(|name| name == "connectorBuildId"));
    assert_eq!(
        schema["oneOf"][0],
        json!({
            "properties":{"connectorBuildId":{"type":"string"},"providerBuildId":false},
            "required":["connectorBuildId"]
        })
    );
    assert_eq!(
        schema["oneOf"][1],
        json!({
            "properties":{"providerBuildId":{"type":"string"},"connectorBuildId":false},
            "required":["providerBuildId"]
        })
    );
}

#[test]
fn test_portable_ignores_unimplemented_extension_data_without_granting_native_authority() {
    for ignored_value in [
        json!(null),
        json!("private-value"),
        json!([1]),
        json!(false),
    ] {
        let mut value = root();
        value["extensions"] = ignored_value.clone();
        let parsed = parse(&value).unwrap();
        assert!(parsed.native.is_none());
        assert!(parsed.ignored_extensions);
        assert_eq!(parsed.manifest, value);
        value["extensions"] = json!({"com.example.unknown":ignored_value});
        let parsed = parse(&value).unwrap();
        assert!(parsed.native.is_none());
        assert_eq!(parsed.ignored_extension_namespaces, ["com.example.unknown"]);
    }
    let mut malformed_native = root();
    malformed_native["extensions"] =
        json!({"io.github.xiaoyugan666.native":"not-a-native-contract"});
    assert!(parse(&malformed_native).is_err());
}

#[test]
fn test_schema_external_refs_rejected() {
    for reference in [
        "https://example.invalid/schema",
        "file:///C:/secret.json",
        "other.json",
        "//example/schema",
    ] {
        let bad = json!({"$ref":reference});
        assert!(validate_configuration(&bad, &json!({})).is_err());
    }
    let local = json!({"$defs":{"port":{"type":"integer","minimum":1}},"type":"object",
        "properties":{"port":{"$ref":"#/$defs/port"}},"additionalProperties":false});
    assert!(validate_configuration(&local, &json!({"port":3})).is_ok());
    assert!(validate_configuration(&local, &json!({"port":0})).is_err());
}

#[test]
fn test_required_secret_applies_only_to_engineering_phase() {
    assert!(validate_configuration(&schema(), &json!({})).is_err());
    let rules = derive_configuration_rules(&schema(), &slots()).unwrap();
    assert_eq!(rules.required_secret_fields, ["dlubal-api-key"]);
    assert!(validate_configuration(&rules.ordinary_schema, &json!({})).is_ok());
    assert!(validate_configuration(
        &rules.ordinary_schema,
        &json!({"dlubal-api-key":"credential"})
    )
    .is_err());
    assert!(validate_configuration(&rules.ordinary_schema, &json!({"unknown":true})).is_err());
    assert!(parse(&root()).is_ok());
}

#[test]
fn test_secret_requirement_matches_signed_schema() {
    assert!(derive_configuration_rules(&schema(), &slots()).is_ok());
    assert!(derive_configuration_rules(&schema(), &[]).is_err());
    let mut public = schema();
    public["properties"]["dlubal-api-key"]["writeOnly"] = json!(false);
    assert!(derive_configuration_rules(&public, &slots()).is_err());
    let mut wrong_type = schema();
    wrong_type["properties"]["dlubal-api-key"]["type"] = json!("integer");
    assert!(derive_configuration_rules(&wrong_type, &slots()).is_err());
    let mut ordinary = schema();
    ordinary["properties"]["port"] = json!({"type":"integer","minimum":1,"maximum":65535});
    ordinary["required"] = json!(["dlubal-api-key", "port"]);
    let rules = derive_configuration_rules(&ordinary, &slots()).unwrap();
    assert!(validate_configuration(&rules.ordinary_schema, &json!({})).is_err());
    assert!(validate_configuration(&rules.ordinary_schema, &json!({"port":1024})).is_ok());
    assert!(validate_configuration(&rules.ordinary_schema, &json!({"port":0})).is_err());
    assert_eq!(ordinary["required"], json!(["dlubal-api-key", "port"]));
}

#[test]
fn test_unsupported_cross_secret_condition_rejected() {
    assert!(derive_configuration_rules(&schema(), &slots()).is_ok());
    let mut conditional = schema();
    conditional["if"] = json!({"required":["dlubal-api-key"]});
    conditional["then"] = json!({"required":["port"]});
    assert!(derive_configuration_rules(&conditional, &slots()).is_err());
    let mut dependency = schema();
    dependency["dependentRequired"] = json!({"dlubal-api-key":["port"]});
    assert!(derive_configuration_rules(&dependency, &slots()).is_err());
}

#[test]
fn test_native_paths_and_routines_are_closed() {
    let mut valid = root();
    valid["extensions"] = json!({"io.github.xiaoyugan666.native":native()});
    assert!(parse(&valid).is_ok());
    for entrypoint in [
        "C:/python.exe",
        "../python.exe",
        "runtime\\python.exe",
        "runtime/CON.exe",
    ] {
        let mut ext = native();
        ext["entrypoint"] = json!(entrypoint);
        let mut manifest = root();
        manifest["extensions"] = json!({"io.github.xiaoyugan666.native":ext});
        assert!(parse(&manifest).is_err(), "unsafe entrypoint accepted");
    }
    let mut ext = native();
    ext["routine"]["kind"] = json!("shell");
    let mut manifest = root();
    manifest["extensions"] = json!({"io.github.xiaoyugan666.native":ext});
    assert!(matches!(
        parse(&manifest),
        Err(PluginError::UnsupportedOperation)
    ));
}

#[test]
fn test_projection_preserves_ordinary_conditions_and_rejects_hidden_secrets() {
    let mut ordinary = schema();
    ordinary["properties"]["mode"] = json!({"type":"string","enum":["local","remote"]});
    ordinary["properties"]["port"] = json!({"type":"integer","minimum":1});
    ordinary["if"] = json!({"properties":{"mode":{"const":"remote"}},"required":["mode"]});
    ordinary["then"] = json!({"required":["port"]});
    let rules = derive_configuration_rules(&ordinary, &slots()).unwrap();
    assert!(validate_configuration(&rules.ordinary_schema, &json!({"mode":"local"})).is_ok());
    assert!(validate_configuration(&rules.ordinary_schema, &json!({"mode":"remote"})).is_err());
    assert!(
        validate_configuration(&rules.ordinary_schema, &json!({"mode":"remote","port":10})).is_ok()
    );
    ordinary["properties"]["settings"] =
        json!({"type":"object","properties":{"hidden":{"type":"string","format":"password"}}});
    assert!(derive_configuration_rules(&ordinary, &slots()).is_err());
}

#[test]
fn test_projection_rejects_object_constraints_that_count_or_embed_secret_fields() {
    for (key, constraint) in [
        ("minProperties", json!(1)),
        ("maxProperties", json!(3)),
        ("const", json!({"dlubal-api-key":"constant-credential"})),
        ("enum", json!([{"dlubal-api-key":"constant-credential"}])),
        ("patternProperties", json!({".*":{"type":"string"}})),
    ] {
        let mut value = schema();
        value[key] = constraint;
        assert!(
            derive_configuration_rules(&value, &slots()).is_err(),
            "unsupported projection accepted: {key}"
        );
    }
}

#[test]
fn test_exported_native_schema_matches_known_protocol_and_closed_routine_shape() {
    use desktop_core::plugins::host::types::NativeExtensionV1;
    let exported = serde_json::to_value(schemars::schema_for!(NativeExtensionV1)).unwrap();
    assert!(validate_configuration(&exported, &native()).is_ok());
    let mut wrong = native();
    wrong["startupEnvelopeVersion"] = json!(1);
    assert!(validate_configuration(&exported, &wrong).is_err());
    wrong = native();
    wrong["protocolVersion"] = json!(999);
    assert!(validate_configuration(&exported, &wrong).is_err());
    wrong = native();
    wrong["routine"]["kind"] = json!("arbitrary-shell");
    assert!(validate_configuration(&exported, &wrong).is_err());
}

#[test]
fn test_connection_projection_and_connect_request_reject_secret_values_and_execution_parameters() {
    use desktop_core::plugins::{
        commands::ConnectPluginRequestV1, host::types::SecretSlotStatusV1,
    };
    let status = json!({"fieldId":"dlubal-api-key","componentId":"dlubal-rfem",
        "requiredForEngineering":true,"configured":false,"revision":0});
    assert!(serde_json::from_value::<SecretSlotStatusV1>(status.clone()).is_ok());
    let mut leaked = status;
    leaked["value"] = json!("credential");
    assert!(serde_json::from_value::<SecretSlotStatusV1>(leaked).is_err());
    let request = json!({"packageId":"dlubal-rfem","expectedRevision":1,
        "requestId":"00000000-0000-0000-0000-000000000001"});
    assert!(serde_json::from_value::<ConnectPluginRequestV1>(request.clone()).is_ok());
    for field in ["toolName", "command", "path", "apiKey"] {
        let mut injected = request.clone();
        injected[field] = json!("input");
        assert!(serde_json::from_value::<ConnectPluginRequestV1>(injected).is_err());
    }
}

#[test]
fn skill_enable_request_rejects_invalid_skill_identity() {
    use desktop_core::plugins::commands::SetPluginSkillEnabledRequestV1;
    let mut request = json!({"packageId":"dlubal-rfem","skillId":"rfem-workflow",
        "expectedRevision":1,"requestId":"00000000-0000-0000-0000-000000000001","enabled":true});
    assert!(serde_json::from_value::<SetPluginSkillEnabledRequestV1>(request.clone()).is_ok());
    for invalid in ["../secret", "UPPER", "", "a/b"] {
        request["skillId"] = json!(invalid);
        assert!(serde_json::from_value::<SetPluginSkillEnabledRequestV1>(request.clone()).is_err());
    }
}

#[test]
fn test_secret_metadata_preserves_labels_and_rejects_embedded_values() {
    let mut full = schema();
    full["properties"]["dlubal-api-key"]["title"] = json!("Dlubal API Key");
    full["properties"]["dlubal-api-key"]["description"] =
        json!("Configure before engineering use.");
    let rules = derive_configuration_rules(&full, &slots()).unwrap();
    assert_eq!(
        rules.configuration_schema["properties"]["dlubal-api-key"]["title"],
        "Dlubal API Key"
    );
    assert_eq!(
        rules.configuration_schema["required"],
        json!(["dlubal-api-key"])
    );
    for (keyword, credential) in [
        ("default", json!("credential")),
        ("example", json!("credential")),
        ("examples", json!(["credential"])),
        ("const", json!("credential")),
        ("enum", json!(["credential"])),
    ] {
        let mut bad = full.clone();
        bad["properties"]["dlubal-api-key"][keyword] = credential;
        assert!(derive_configuration_rules(&bad, &slots()).is_err());
    }
}

#[test]
fn test_projection_rejects_secret_implicit_object_constraints_but_keeps_nested_ordinary_constraints(
) {
    let mut full = schema();
    full["allOf"] =
        json!([{"properties":{"port":{"type":"integer"}},"additionalProperties":false}]);
    assert!(derive_configuration_rules(&full, &slots()).is_err());
    full.as_object_mut().unwrap().remove("allOf");
    full["properties"]["settings"] = json!({"type":"object","minProperties":1,
        "additionalProperties":false,"properties":{"port":{"type":"integer","minimum":1}}});
    let rules = derive_configuration_rules(&full, &slots()).unwrap();
    assert!(
        validate_configuration(&rules.ordinary_schema, &json!({"settings":{"port":1024}})).is_ok()
    );
    assert!(validate_configuration(&rules.ordinary_schema, &json!({"settings":{}})).is_err());
    assert!(
        validate_configuration(&rules.ordinary_schema, &json!({"settings":{"port":0}})).is_err()
    );
}

#[test]
fn test_configuration_metadata_rejects_declared_secret_fields_at_any_depth() {
    for keyword in ["default", "examples"] {
        let mut full = schema();
        let exposed = json!({"dlubal-api-key":"metadata-credential-canary"});
        full[keyword] = if keyword == "examples" {
            json!([exposed])
        } else {
            exposed
        };
        assert!(
            derive_configuration_rules(&full, &slots()).is_err(),
            "root {keyword} exposed a secret field"
        );

        let mut nested = schema();
        nested["properties"]["settings"] = json!({"type":"object","additionalProperties":false,
            "properties":{"port":{"type":"integer"}}});
        let exposed = json!({"auth":[{"dlubal-api-key":"nested-metadata-credential-canary"}]});
        nested["properties"]["settings"][keyword] = if keyword == "examples" {
            json!([exposed])
        } else {
            exposed
        };
        assert!(
            derive_configuration_rules(&nested, &slots()).is_err(),
            "nested ordinary {keyword} exposed a secret field"
        );
    }
}

#[test]
fn test_configuration_metadata_preserves_ordinary_defaults_and_examples() {
    let mut full = schema();
    full["properties"]["port"] =
        json!({"type":"integer","minimum":1,"default":1024,"example":4096,"examples":[2048]});
    full["properties"]["settings"] = json!({"type":"object","additionalProperties":false,
        "properties":{"mode":{"type":"string"}},"default":{"mode":"local"},"examples":[{"mode":"remote"}]});
    full["default"] = json!({"port":1024,"settings":{"mode":"local"}});
    full["examples"] = json!([{"port":2048,"settings":{"mode":"remote"}}]);
    let rules = derive_configuration_rules(&full, &slots()).unwrap();
    assert_eq!(rules.configuration_schema, full);
    assert_eq!(
        rules.ordinary_schema["default"],
        json!({"port":1024,"settings":{"mode":"local"}})
    );
    assert_eq!(
        rules.ordinary_schema["examples"],
        json!([{"port":2048,"settings":{"mode":"remote"}}])
    );
    assert_eq!(rules.ordinary_schema["properties"]["port"]["default"], 1024);
    assert_eq!(rules.ordinary_schema["properties"]["port"]["example"], 4096);
    assert_eq!(
        rules.ordinary_schema["properties"]["settings"]["examples"],
        json!([{"mode":"remote"}])
    );
    assert!(validate_configuration(
        &rules.ordinary_schema,
        &json!({"port":1024,"settings":{"mode":"local"}})
    )
    .is_ok());
}

#[test]
fn test_draft4_secret_only_required_projects_to_a_valid_ordinary_schema() {
    let mut full = schema();
    full["$schema"] = json!("http://json-schema.org/draft-04/schema#");
    assert!(validate_configuration(&full, &json!({"dlubal-api-key":"credential"})).is_ok());
    assert!(validate_configuration(&full, &json!({})).is_err());
    let rules = derive_configuration_rules(&full, &slots()).unwrap();
    assert_eq!(rules.required_secret_fields, ["dlubal-api-key"]);
    assert_eq!(
        rules.configuration_schema["required"],
        json!(["dlubal-api-key"])
    );
    assert!(rules.ordinary_schema.get("required").is_none());
    assert!(validate_configuration(&rules.ordinary_schema, &json!({})).is_ok());
    assert!(validate_configuration(
        &rules.ordinary_schema,
        &json!({"dlubal-api-key":"credential"})
    )
    .is_err());
    assert!(validate_configuration(&rules.ordinary_schema, &json!({"unknown":true})).is_err());

    full["properties"]["port"] = json!({"type":"integer","minimum":1});
    full["required"] = json!(["dlubal-api-key", "port"]);
    let rules = derive_configuration_rules(&full, &slots()).unwrap();
    assert_eq!(rules.ordinary_schema["required"], json!(["port"]));
    assert!(validate_configuration(&rules.ordinary_schema, &json!({})).is_err());
    assert!(validate_configuration(&rules.ordinary_schema, &json!({"port":1024})).is_ok());
}

#[path = "fixtures/plugins/mod.rs"]
#[allow(dead_code)]
mod fixtures;

#[test]
fn test_new_package_identity_uses_existing_routine() {
    let directory = tempfile::tempdir().unwrap();
    let root = fixtures::unified::prepare_unified_fixture("fixture-engineering", directory.path());
    let parsed = parse_plugin_manifest(&std::fs::read(root).unwrap()).unwrap();
    assert_eq!(parsed.identity.package_id, "fixture-engineering");
    let native = parsed.native.unwrap();
    assert_eq!(
        serde_json::to_value(native.routine).unwrap(),
        json!({"kind":"managed-connector","version":1})
    );
    assert_eq!(native.startup_envelope_version, 3);
}

#[test]
fn test_fixture_signature_never_authorizes_stable() {
    use desktop_core::plugins::host::trust::PublisherTrust;
    use ed25519_dalek::SigningKey;
    let signed = fixtures::unified::fixture_signed_release();
    assert_eq!(signed.release.package_id, "fixture-engineering");
    let fixture_trust = PublisherTrust::new([(
        "internal-fixture-only".into(),
        SigningKey::from_bytes(&[9; 32]).verifying_key().to_bytes(),
    )]);
    assert!(fixture_trust.verify(&signed, 10, None).is_ok());
    assert!(matches!(
        PublisherTrust::production().verify(&signed, 10, None),
        Err(PluginError::UntrustedRelease)
    ));
    let mut mislabelled = signed;
    mislabelled.publisher_key_id = "publisher-v1".into();
    assert!(matches!(
        PublisherTrust::production().verify(&mislabelled, 10, None),
        Err(PluginError::UntrustedRelease)
    ));
}

#[test]
fn test_fixture_source_negative_contracts_and_receipt_validation() {
    let directory = tempfile::tempdir().unwrap();
    let path = fixtures::unified::prepare_unified_fixture("fixture-engineering", directory.path());
    let bytes = std::fs::read(path).unwrap();
    let parsed = parse_plugin_manifest(&bytes).unwrap();
    let native = parsed.native.clone().unwrap();
    let mut release = fixtures::unified::fixture_signed_release().release;
    release.startup_envelope_version = native.startup_envelope_version;
    release.platform = native.platform.clone();
    release.software = native.software.clone();
    release.adapter = native.adapter.clone();
    assert!(parsed.verify_receipt(&release).is_ok());
    assert!(ReleaseManifestV1::decode(&serde_json::to_vec(&release).unwrap()).is_ok());
    let mut value: Value = serde_json::from_slice(&bytes).unwrap();
    value["extensions"]["io.github.xiaoyugan666.native"]["entrypoint"] = json!("../python.exe");
    assert!(parse(&value).is_err());
    value = serde_json::from_slice(&bytes).unwrap();
    value["extensions"]["io.github.xiaoyugan666.native"]["routine"]["kind"] = json!("shell");
    assert!(parse(&value).is_err());
    let schema: Value = serde_json::from_slice(
        &std::fs::read(directory.path().join("configuration.schema.json")).unwrap(),
    )
    .unwrap();
    assert!(validate_configuration(&schema, &json!({"privateKey":"untrusted"})).is_err());
}
