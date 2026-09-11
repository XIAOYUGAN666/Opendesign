fn main() {
    tauri_build::try_build(tauri_build::Attributes::new().app_manifest(
        tauri_build::AppManifest::new().commands(&[
            "retry_agent_server",
            "get_agent_server_status",
            "retry_api_server",
            "get_api_server_status",
            "pick_workspace_folder",
            "get_application_permission_profile",
            "set_application_permission_profile",
            "reset_application_permission_profile",
        ]),
    ))
    .expect("failed to build Tauri permissions");
}
