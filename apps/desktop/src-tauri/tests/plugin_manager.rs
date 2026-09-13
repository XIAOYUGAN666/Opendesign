use desktop_core::plugins::{manager::PluginManager, types::PluginError};

#[tokio::test]
async fn manager_exposes_durable_initial_state_and_validates_mutations() {
    let root = tempfile::tempdir().unwrap();
    let manager = PluginManager::open(root.path()).unwrap();

    let plugin = manager.get("dlubal-rfem").unwrap();
    assert_eq!(plugin.schema_version, 1);
    assert_eq!(plugin.installation_state, "notInstalled");
    assert_eq!(plugin.process_state, "stopped");
    assert_eq!(plugin.attachment_state, "detached");
    assert_eq!(plugin.generation, None);
    assert_eq!(plugin.revision, 1);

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
