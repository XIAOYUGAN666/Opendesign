use desktop_core::plugins::host as transaction_host;
use desktop_core::plugins::host::{
    installer::{Installer, PackageInstallOperationContext},
    manifest::derive_configuration_rules,
    types::{PluginError, SecretSlotV1},
};
use serde_json::json;
use std::sync::atomic::AtomicBool;
#[path = "fixtures/plugins/transactions.rs"]
#[allow(dead_code)]
mod transactions;

fn install(root: &std::path::Path, schema: serde_json::Value) -> Installer {
    let installer = Installer::open(root).unwrap();
    let (verified, bytes, trusted_root, _, _) = transactions::signed_package_with_configuration(
        false,
        false,
        "fixture-engineering",
        true,
        "0.1.0",
        Some(serde_json::to_vec(&schema).unwrap()),
    );
    installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "a".repeat(32)),
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &trusted_root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    installer
}

fn schema() -> serde_json::Value {
    json!({"type":"object","additionalProperties":false,"required":["dlubal-api-key"],"properties":{
        "dlubal-api-key":{"type":"string","format":"password","writeOnly":true,"minLength":2},
        "options":{"type":"object","additionalProperties":false,"properties":{"nested":{"type":"array","items":{"type":"integer"}}}}
    }})
}

fn ordinary() -> serde_json::Value {
    derive_configuration_rules(
        &schema(),
        &[SecretSlotV1 {
            field_id: "dlubal-api-key".into(),
            component_id: "fixture-engineering".into(),
        }],
    )
    .unwrap()
    .ordinary_schema
}

#[test]
fn test_nested_values_are_copied_and_revisions_cas() {
    let directory = tempfile::tempdir().unwrap();
    let installer = install(directory.path(), schema());
    let mut input = json!({"options":{"nested":[1,2]}});
    let saved = installer
        .save_configuration("fixture-engineering", 2, 0, &ordinary(), input.clone())
        .unwrap();
    input["options"]["nested"][0] = json!(99);
    assert_eq!(saved.values["options"]["nested"][0], 1);
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .values,
        saved.values
    );
    assert!(matches!(
        installer.save_configuration("fixture-engineering", 2, 1, &ordinary(), json!({})),
        Err(PluginError::RevisionConflict)
    ));
    assert!(matches!(
        installer.save_configuration("fixture-engineering", 3, 0, &ordinary(), json!({})),
        Err(PluginError::RevisionConflict)
    ));
    drop(installer);
    let reopened = Installer::open(directory.path()).unwrap();
    assert_eq!(
        reopened
            .configuration("fixture-engineering")
            .unwrap()
            .values,
        saved.values
    );
}

#[test]
fn test_schema_rejects_unknown_or_secret_fields() {
    let directory = tempfile::tempdir().unwrap();
    let installer = install(directory.path(), schema());
    for values in [
        json!({"unknown":true}),
        json!({"dlubal-api-key":"fixture-secret-only"}),
        json!({"options":{"nested":["bad"]}}),
    ] {
        assert!(matches!(
            installer.save_configuration("fixture-engineering", 2, 0, &ordinary(), values),
            Err(PluginError::InvalidContract)
        ));
    }
    assert_eq!(installer.records().unwrap().revision, 2);
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .revision,
        0
    );
}

#[test]
fn test_required_secret_does_not_reject_empty_ordinary_config() {
    let directory = tempfile::tempdir().unwrap();
    let installer = install(directory.path(), schema());
    let saved = installer
        .save_configuration("fixture-engineering", 2, 0, &ordinary(), json!({}))
        .unwrap();
    assert_eq!((saved.revision, saved.effective_resource_revision), (1, 0));
    let second = installer
        .save_configuration("fixture-engineering", 3, 1, &ordinary(), json!({}))
        .unwrap();
    assert_eq!(
        (second.revision, second.effective_resource_revision),
        (2, 0)
    );
    assert_eq!(installer.package_records().unwrap()[0].generation, 0);
}

#[test]
fn test_restart_config_waits_for_old_resource() {
    use transaction_host::agent_contract_validation::decode_private_control;
    let directory = tempfile::tempdir().unwrap();
    let installer = install(directory.path(), schema());
    installer
        .save_configuration("fixture-engineering", 2, 0, &ordinary(), json!({}))
        .unwrap();
    let release = installer.package_records().unwrap()[0].release.clone();
    let resource = json!({"identity":{"sourceIdentity":"github:XIAOYUGAN666/opendesign-plugins","packageId":"fixture-engineering"},
        "pluginVersion":release.plugin_version.to_string(),"artifactVariantId":release.artifact_variant_id,
        "connectorBuildId":release.connector_build_id,"toolCatalogDigest":release.tool_catalog_digest,
        "configurationRevision":1,"resourceRevision":1,"secretRevision":0});
    let operation = uuid::Uuid::new_v4().to_string();
    let request_json = json!({"operationId":operation,"resource":resource,"expectedRevision":3,"action":"configure"});
    let request = decode_private_control(&serde_json::to_vec(&request_json).unwrap()).unwrap();
    let decision = decode_private_control(&serde_json::to_vec(&json!({"operationId":operation,"resource":resource,"revision":3,"status":"granted","threadIds":[]})).unwrap()).unwrap();
    let mut completion_json = request_json.clone();
    completion_json["observed"] = json!("completed");
    let completion =
        decode_private_control(&serde_json::to_vec(&completion_json).unwrap()).unwrap();
    installer
        .acknowledge_configuration(&request, &decision, &completion)
        .unwrap();
    let before = serde_json::to_value(installer.package_records().unwrap()).unwrap();
    let second = installer
        .save_configuration(
            "fixture-engineering",
            4,
            1,
            &ordinary(),
            json!({"options":{"nested":[3]}}),
        )
        .unwrap();
    assert_eq!(
        (second.revision, second.effective_resource_revision),
        (2, 1)
    );
    assert_ne!(second.revision, second.effective_resource_revision);
    assert_eq!(
        serde_json::to_value(installer.package_records().unwrap()).unwrap(),
        before
    );
    assert!(installer
        .acknowledge_configuration(&request, &decision, &completion)
        .is_err());
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .effective_resource_revision,
        1
    );
}
