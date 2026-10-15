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
