//! Generic maintenance behavior. Synthetic signed bytes, never engineering assets.
use desktop_core::plugins::{
    commands::UninstallPluginRequestV2,
    host::{
        installer::{Installer, PackageInstallOperationContext},
        marketplace::MarketplaceClient,
        types::PluginError,
    },
    manager::PluginManager,
};
use std::{fs, sync::atomic::AtomicBool};

#[path = "fixtures/plugins/mod.rs"]
mod fixtures;
use desktop_core::plugins::host as transaction_host;
#[path = "fixtures/plugins/transactions.rs"]
mod transactions;

#[tokio::test]
async fn unavailable_agent_refuses_generic_uninstall_without_queue_or_asset_mutation() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, archive, manifest, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let record = installer
        .install_package(
            &verified,
            &archive,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &manifest,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let revision = installer.records().unwrap().revision;
    let directory = installer.package_path(&record.release).unwrap();
    drop(installer);
    let market = MarketplaceClient::open(root.path(), trust).unwrap();
    let manager = PluginManager::open_with_market(root.path(), market).unwrap();
    let result = manager
        .uninstall_generic(UninstallPluginRequestV2 {
            package_id: "fixture-engineering".into(),
            expected_revision: revision,
            request_id: uuid::Uuid::new_v4(),
        })
        .await;
    assert_eq!(
        result.err(),
        Some(PluginError::AgentUnavailable),
        "maintenance must reach its authority before queuing or changing assets"
    );
    drop(manager);
    let installer = Installer::open(root.path()).unwrap();
    assert_eq!(installer.records().unwrap().revision, revision);
    assert_eq!(installer.package_records().unwrap().len(), 1);
    assert!(directory.is_dir());
    assert!(fs::read_dir(root.path().join("operations"))
        .unwrap()
        .next()
        .is_none());
}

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
                kind: desktop_core::plugins::operation::OperationTargetKind::Connector,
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
fn cancellation_cannot_set_flag_after_publish_boundary() {
    let (_root, registry, id) = cancellation_fixture(false);
    assert_eq!(
        registry.cancel_requested(&id).err(),
        Some(PluginError::UnsupportedOperation)
    );
    assert!(!registry
        .entry(&id)
        .unwrap()
        .cancelled
        .load(std::sync::atomic::Ordering::Acquire));
    assert!(!registry.get(&id).unwrap().cancel_requested);
}

#[test]
fn publish_wins_cancel_race_without_mutating_terminal_revision() {
    use desktop_core::plugins::operation::PluginOperationStateV2;
    let (_root, registry, id) = cancellation_fixture(true);
    let completed = registry
        .update(&id, true, |op| {
            op.state = PluginOperationStateV2::Succeeded;
            op.can_cancel = false;
        })
        .unwrap();
    let cancelled = registry.cancel_requested(&id).unwrap();
    assert_eq!(cancelled.state, PluginOperationStateV2::Succeeded);
    assert_eq!(cancelled.revision, completed.revision);
    assert!(!registry
        .entry(&id)
        .unwrap()
        .cancelled
        .load(std::sync::atomic::Ordering::Acquire));
}

#[test]
fn restart_reconciles_pending_operation_from_committed_authority() {
    use desktop_core::plugins::operation::{OperationRegistry, PluginOperationStateV2};
    let (root, registry, id) = cancellation_fixture(true);
    registry.cancel_requested(&id).unwrap();
    drop(registry);
    let reopened = OperationRegistry::open(root.path()).unwrap();
    let settled = reopened.recover_active(|_| true).unwrap();
    assert_eq!(settled.len(), 1);
    assert_eq!(settled[0].operation_id, id);
    assert_eq!(settled[0].state, PluginOperationStateV2::Succeeded);
    assert!(!settled[0].cancel_requested);
    assert!(reopened.recover_active(|_| true).unwrap().is_empty());
}

#[test]
fn cancel_one_package_keeps_other_operation_unchanged() {
    let (_root, registry, first) = cancellation_fixture(true);
    let entry = registry.entry(&first).unwrap();
    let mut other = entry.operation.clone();
    other.operation_id = uuid::Uuid::new_v4().to_string();
    other.package_id = "another-package".into();
    let second = other.operation_id.clone();
    registry
        .create(
            other,
            entry.target,
            std::sync::Arc::new(AtomicBool::new(false)),
        )
        .unwrap();
    let before = registry.get(&second).unwrap();
    registry.cancel_requested(&first).unwrap();
    let after = registry.get(&second).unwrap();
    assert_eq!(after.revision, before.revision);
    assert_eq!(after.state, before.state);
    assert!(!after.cancel_requested);
    assert!(!registry
        .entry(&second)
        .unwrap()
        .cancelled
        .load(std::sync::atomic::Ordering::Acquire));
}

#[cfg(windows)]
#[test]
fn cleanup_failure_does_not_report_cancelled_or_remove_other_assets() {
    use desktop_core::plugins::host::installer::InstallProgressStage;
    use std::{os::windows::fs::OpenOptionsExt, sync::Mutex};
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, raw, _, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let operation = uuid::Uuid::new_v4();
    let cancelled = AtomicBool::new(false);
    let held = Mutex::new(None);
    let unrelated = root.path().join("unrelated-owned-by-another-operation");
    fs::write(&unrelated, b"preserve").unwrap();
    let result = installer.install_package(
        &verified,
        &bytes,
        &PackageInstallOperationContext {
            cancelled: &cancelled,
            operation_id: operation,
            connector_id: &format!("ci_{}", uuid::Uuid::new_v4().simple()),
            expected_revision: 1,
            accepted_at: 10,
            trusted_plugin_root: &raw,
            report_stage: |stage| {
                if stage == InstallProgressStage::Verifying {
                    let archive = root.path().join("staging").join(format!("{operation}.zip"));
                    *held.lock().unwrap() = Some(
                        fs::OpenOptions::new()
                            .read(true)
                            .share_mode(0)
                            .open(archive)
                            .unwrap(),
                    );
                    cancelled.store(true, std::sync::atomic::Ordering::Release);
                }
            },
        },
    );
    assert!(result.is_err());
    assert_ne!(result.err(), Some(PluginError::OperationCancelled));
    assert_eq!(fs::read(&unrelated).unwrap(), b"preserve");
    assert!(installer.package_records().unwrap().is_empty());
    drop(held);
}
