use desktop_core::plugins::{
    host::types::PluginError,
    manager::{PluginLifecycleHintV1, PluginManager},
};

#[tokio::test]
async fn manager_exposes_durable_initial_state_and_validates_mutations() {
    let root = tempfile::tempdir().unwrap();
    let manager = PluginManager::open(root.path()).unwrap();

    let plugin = manager.get("dlubal-rfem").unwrap();
    assert_eq!(plugin.schema_version, 1);
    assert_eq!(plugin.generation, None);
    assert_eq!(plugin.revision, 1);
    let rfem_initial = serde_json::to_value(&plugin).unwrap();
    assert_eq!(rfem_initial["detail"]["kind"], "dlubalRfem");
    assert_eq!(rfem_initial["detail"]["installationState"], "notInstalled");
    assert_eq!(rfem_initial["detail"]["processState"], "stopped");
    assert_eq!(rfem_initial["detail"]["attachmentState"], "detached");

    let list = manager.list().unwrap();
    assert_eq!(
        list.iter()
            .map(|plugin| plugin.package_id.as_str())
            .collect::<Vec<_>>(),
        ["dlubal-rfem", "rhino"]
    );
    let rhino = manager.get("rhino").unwrap();
    assert_eq!(rhino.display_name, "Rhino");
    let public_rhino = serde_json::to_string(&rhino).unwrap();
    let rhino_json: serde_json::Value = serde_json::from_str(&public_rhino).unwrap();
    assert_eq!(rhino_json["detail"]["kind"], "rhino");
    assert_eq!(rhino_json["detail"]["installationState"], "notInstalled");
    assert!(rhino_json["detail"].get("credentialConfigured").is_none());
    assert!(rhino_json["detail"].get("detectedSoftware").is_none());
    assert!(!public_rhino.contains("Yak.exe"));
    assert!(!public_rhino.contains("Rhino.exe"));
    assert!(!public_rhino.contains(":\\"));

    let rfem_json = serde_json::to_value(manager.get("dlubal-rfem").unwrap()).unwrap();
    assert_eq!(rfem_json["detail"]["kind"], "dlubalRfem");
    assert!(rfem_json["detail"].get("credentialConfigured").is_some());
    assert_eq!(
        manager.get("not-registered").unwrap_err(),
        PluginError::InvalidContract
    );

    let hint = PluginLifecycleHintV1::from(&rhino);
    let hint_json = serde_json::to_value(hint).unwrap();
    assert_eq!(hint_json["packageId"], "rhino");
    assert_eq!(hint_json["revision"], rhino.revision);
    for forbidden in ["token", "port", "url", "path", "processId", "pid"] {
        assert!(hint_json.get(forbidden).is_none(), "{forbidden}");
    }

    assert_eq!(
        manager
            .install("unknown", "si_invalid", 1)
            .await
            .unwrap_err(),
        PluginError::InvalidContract
    );
    assert_eq!(
        manager
            .install("dlubal-rfem", "si_invalid", 0)
            .await
            .unwrap_err(),
        PluginError::RevisionConflict
    );
    assert_eq!(
        manager
            .stop(&format!("ci_{}", "a".repeat(32)), 1, false)
            .await
            .unwrap_err(),
        PluginError::InvalidContract
    );
    assert_eq!(
        manager.get_operation(uuid::Uuid::new_v4()).unwrap_err(),
        PluginError::InvalidContract
    );
}

#[test]
fn plugin_presentation_is_host_owned_for_both_packages() {
    let root = tempfile::tempdir().unwrap();
    let manager = PluginManager::open(root.path()).unwrap();
    let rfem = serde_json::to_value(manager.get("dlubal-rfem").unwrap()).unwrap();
    let rhino = serde_json::to_value(manager.get("rhino").unwrap()).unwrap();

    assert_eq!(rfem["presentation"]["iconKey"], "dlubalRfem");
    assert_eq!(rhino["presentation"]["iconKey"], "rhino");
    for plugin in [&rfem, &rhino] {
        assert!(plugin["presentation"]["summary"]
            .as_str()
            .is_some_and(|value| !value.is_empty()));
        assert!(plugin["presentation"]["overview"]
            .as_array()
            .is_some_and(|value| !value.is_empty()));
        assert_eq!(plugin["presentation"]["links"], serde_json::json!([]));
    }
}

#[tokio::test]
async fn install_request_ids_replay_the_same_result_and_reject_changed_payloads() {
    let root = tempfile::tempdir().unwrap();
    let manager = PluginManager::open(root.path()).unwrap();
    let request_id = uuid::Uuid::new_v4();

    let first = manager
        .install_package("not-registered", None, 1, request_id)
        .await
        .unwrap_err();
    assert_eq!(first, PluginError::InvalidContract);
    assert_eq!(
        manager
            .install_package("not-registered", None, 1, request_id)
            .await
            .unwrap_err(),
        first
    );
    assert_eq!(
        manager
            .install_package("rhino", None, 1, request_id)
            .await
            .unwrap_err(),
        PluginError::RevisionConflict
    );
}
