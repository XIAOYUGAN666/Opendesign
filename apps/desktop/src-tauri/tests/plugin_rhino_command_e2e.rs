use desktop_core::plugins::{host::types::PluginError, manager::PluginManager};
use serde_json::Value;
use std::{fs, path::Path};

const BUNDLED_CATALOG: &[u8] = include_bytes!("../resources/plugins/catalog.v1.json");

fn has_rhino_release(catalog: &[u8]) -> bool {
    let value: Value = serde_json::from_slice(catalog).unwrap();
    value["releases"]
        .as_array()
        .unwrap()
        .iter()
        .any(|release| release["release"]["packageId"] == "rhino")
}

fn installed_packages(root: &Path) -> Vec<String> {
    let legacy_path = root.join("installations.json");
    let log_path = legacy_path.with_extension("jsonl");
    let value: Value = if log_path.exists() {
        let contents = fs::read_to_string(log_path).unwrap();
        let snapshot: Value = serde_json::from_str(contents.lines().last().unwrap()).unwrap();
        snapshot["payload"].clone()
    } else if legacy_path.exists() {
        serde_json::from_slice(&fs::read(legacy_path).unwrap()).unwrap()
    } else {
        return Vec::new();
    };
    value["installations"]
        .as_array()
        .unwrap()
        .iter()
        .filter_map(|item| item["release"]["packageId"].as_str().map(str::to_owned))
        .collect()
}

#[tokio::test]
async fn manager_rhino_commands_reject_stale_mutations_without_a_bundled_release() {
    assert!(!has_rhino_release(BUNDLED_CATALOG));

    let root = tempfile::tempdir().unwrap();
    let manager = PluginManager::open(root.path()).unwrap();
    let before = manager.get_legacy("rhino").unwrap();
    let refreshed = manager.refresh("rhino").await.unwrap();
    assert_eq!(refreshed.package_id, "rhino");
    assert_eq!(refreshed.revision, before.revision);

    let stale_revision = before.revision + 1;
    let request_id = uuid::Uuid::new_v4();
    let first_install = manager
        .install_package("rhino", None, stale_revision, request_id)
        .await
        .unwrap_err();
    assert_eq!(first_install, PluginError::RevisionConflict);
    assert_eq!(
        manager
            .install_package("rhino", None, stale_revision, request_id)
            .await
            .unwrap_err(),
        first_install
    );

    let retry_id = uuid::Uuid::new_v4();
    assert_eq!(
        manager
            .retry("rhino", stale_revision, retry_id)
            .await
            .unwrap_err(),
        PluginError::RevisionConflict
    );
    assert_eq!(
        manager
            .retry("rhino", stale_revision, retry_id)
            .await
            .unwrap_err(),
        PluginError::RevisionConflict
    );
    assert_eq!(
        manager
            .uninstall(
                "ci_00000000000000000000000000000000",
                before.revision,
                false
            )
            .await
            .unwrap_err(),
        PluginError::InvalidContract
    );

    assert!(installed_packages(root.path()).is_empty());
    assert!(!root.path().join("downloads").exists());
    assert!(!root
        .path()
        .join("rhino-native-state/native-install.json")
        .exists());
    assert!(!root
        .path()
        .join("rhino-native-state/native-install.jsonl")
        .exists());

    let after = manager.get_legacy("rhino").unwrap();
    assert!(after.connector_instance_id.is_none());
    assert!(after.generation.is_none());
    assert_eq!(after.error, None);
    manager.shutdown().await;
}
