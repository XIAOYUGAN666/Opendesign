use std::sync::atomic::AtomicBool;
fn cancellation_fixture(
    can_cancel: bool,
) -> (
    tempfile::TempDir,
    desktop_core::plugins::operation::OperationRegistry,
    String,
) {
    use desktop_core::plugins::operation::*;
    let root = tempfile::tempdir().unwrap();
    let registry = OperationRegistry::open(root.path()).unwrap();
    let id = uuid::Uuid::new_v4().to_string();
    registry
        .create(
            PluginOperationV3 {
                schema_version: 3,
                operation_id: id.clone(),
                package_id: "fixture-engineering".into(),
                kind: PluginOperationKindV2::Install,
                state: PluginOperationStateV2::Running,
                stage: PluginOperationStageV2::Publishing,
                revision: 1,
                bytes_completed: None,
                bytes_total: None,
                cancel_requested: false,
                can_cancel,
                started_at_ms: 1,
                updated_at_ms: 1,
                error: None,
            },
            OperationTarget {
                kind: desktop_core::plugins::operation::OperationTargetKind::OfficialSkill,
                release_sequence: 1,
                plugin_version: "0.1.0".parse().unwrap(),
                archive_digest: format!("sha256:{}", "a".repeat(64)),
                request_id: None,
                expected_revision: None,
                software_identity: None,
            },
            std::sync::Arc::new(AtomicBool::new(false)),
        )
        .unwrap();
    (root, registry, id)
}

#[test]
fn skill_operation_identity_is_rediscoverable_after_restart() {
    use desktop_core::plugins::operation::OperationRegistry;
    let (root, registry, id) = cancellation_fixture(true);
    assert_eq!(registry.skill_operations().unwrap()[0].operation_id, id);
    drop(registry);
    let restored = OperationRegistry::open(root.path()).unwrap();
    assert_eq!(restored.skill_operations().unwrap()[0].operation_id, id);
}

#[test]
fn skill_operation_list_excludes_connector_targets_and_private_metadata() {
    use desktop_core::plugins::operation::OperationTargetKind;
    let (_root, registry, id) = cancellation_fixture(true);
    let mut entry = registry.entry(&id).unwrap();
    entry.operation.operation_id = uuid::Uuid::new_v4().to_string();
    entry.operation.package_id = "connector-package".into();
    entry.target.kind = OperationTargetKind::Connector;
    registry
        .create(entry.operation, entry.target, entry.cancelled)
        .unwrap();
    let operations = registry.skill_operations().unwrap();
    assert_eq!(operations.len(), 1);
    assert_eq!(operations[0].operation_id, id);
    let json = serde_json::to_value(&operations).unwrap();
    assert!(json[0].get("target").is_none());
    assert!(json[0].get("root").is_none());
}
