use desktop_core::plugins::{host::types::PluginError, manager::PluginManager};

#[tokio::test]
async fn retry_is_rejected_before_a_rhino_release_is_installed() {
    let root = tempfile::tempdir().unwrap();
    let manager = PluginManager::open(root.path()).unwrap();
    let before = manager.get_legacy("rhino").unwrap();

    let request_id = uuid::Uuid::new_v4();
    assert_eq!(
        manager
            .retry("rhino", before.revision, request_id)
            .await
            .unwrap_err(),
        PluginError::AttachmentRejected
    );
    assert_eq!(
        manager
            .retry("rhino", before.revision, request_id)
            .await
            .unwrap_err(),
        PluginError::AttachmentRejected
    );
    assert_eq!(
        manager
            .retry("dlubal-rfem", before.revision, request_id)
            .await
            .unwrap_err(),
        PluginError::RevisionConflict
    );

    let after = serde_json::to_value(manager.get_legacy("rhino").unwrap()).unwrap();
    assert_eq!(after["detail"]["kind"], "rhino");
    assert_eq!(after["detail"]["providerState"], "stopped");
    assert_eq!(after["generation"], serde_json::Value::Null);
}

#[tokio::test]
async fn concurrent_package_refreshes_remain_bound_to_their_registered_owner() {
    let root = tempfile::tempdir().unwrap();
    let manager = PluginManager::open(root.path()).unwrap();
    let (rfem, rhino) = tokio::join!(manager.refresh("dlubal-rfem"), manager.refresh("rhino"));

    assert_eq!(rfem.unwrap().package_id, "dlubal-rfem");
    assert_eq!(rhino.unwrap().package_id, "rhino");
    assert_eq!(
        manager.refresh("not-registered").await.unwrap_err(),
        PluginError::InvalidContract
    );
}
