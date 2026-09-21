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
    let path = root.join("installations.json");
    if !path.exists() {
        return Vec::new();
    }
    let value: Value = serde_json::from_slice(&fs::read(path).unwrap()).unwrap();
    value["installations"]
        .as_array()
        .unwrap()
        .iter()
        .filter_map(|item| item["release"]["packageId"].as_str().map(str::to_owned))
        .collect()
}

#[tokio::test]
async fn manager_rhino_commands_stay_fail_closed_without_a_published_signed_release() {
    assert!(!has_rhino_release(BUNDLED_CATALOG));

    let root = tempfile::tempdir().unwrap();
    let manager = PluginManager::open(root.path()).unwrap();
    let before = manager.get("rhino").unwrap();
    let refreshed = manager.refresh("rhino").await.unwrap();
    assert_eq!(refreshed.package_id, "rhino");
    assert_eq!(refreshed.revision, before.revision);

    let request_id = uuid::Uuid::new_v4();
    let first_install = manager
        .install_package("rhino", None, before.revision, request_id)
        .await
        .unwrap_err();
    assert!(matches!(
        first_install,
        PluginError::AttachmentRejected | PluginError::CatalogUnavailable
    ));
    assert_eq!(
        manager
            .install_package("rhino", None, before.revision, request_id)
            .await
            .unwrap_err(),
        first_install
    );

    let retry_id = uuid::Uuid::new_v4();
    assert_eq!(
        manager
            .retry("rhino", before.revision, retry_id)
            .await
            .unwrap_err(),
        PluginError::AttachmentRejected
    );
    assert_eq!(
        manager
            .retry("rhino", before.revision, retry_id)
            .await
            .unwrap_err(),
        PluginError::AttachmentRejected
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

    let after = manager.get("rhino").unwrap();
    assert!(after.connector_instance_id.is_none());
    assert!(after.generation.is_none());
    assert_eq!(after.error, None);
    manager.shutdown().await;
}
