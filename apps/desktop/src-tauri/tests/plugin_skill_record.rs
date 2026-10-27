use desktop_core::plugins::host::installer::{Installer, PackageInstallOperationContext};
use std::sync::atomic::AtomicBool;

#[path = "fixtures/plugins/mod.rs"]
mod fixtures;
use desktop_core::plugins::host as transaction_host;
#[path = "fixtures/plugins/transactions.rs"]
mod transactions;

#[test]
fn installation_persists_default_enabled_choices_for_signed_skills() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, raw, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "4".repeat(32)),
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &raw,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let records = installer.package_records().unwrap();
    assert!(records[0].skill_preferences.is_enabled("fixture"));
    let revision = installer.records().unwrap().revision;
    installer
        .set_package_skill_enabled("fixture-engineering", "fixture", revision, false, &trust)
        .unwrap();
    assert!(!installer.package_records().unwrap()[0]
        .skill_preferences
        .is_enabled("fixture"));
    assert!(installer
        .set_package_skill_enabled("fixture-engineering", "fixture", revision, true, &trust)
        .is_err());
    let revision = installer.records().unwrap().revision;
    assert!(installer
        .set_package_skill_enabled("fixture-engineering", "missing", revision, true, &trust)
        .is_err());
    let (updated, updated_bytes, updated_root, _, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.2.0");
    installer
        .install_package(
            &updated,
            &updated_bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "4".repeat(32)),
                expected_revision: revision,
                accepted_at: 10,
                trusted_plugin_root: &updated_root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    assert!(!installer.package_records().unwrap()[0]
        .skill_preferences
        .is_enabled("fixture"));
    drop(installer);
    let reopened = Installer::open(root.path()).unwrap();
    assert!(!reopened.package_records().unwrap()[0]
        .skill_preferences
        .is_enabled("fixture"));
}
