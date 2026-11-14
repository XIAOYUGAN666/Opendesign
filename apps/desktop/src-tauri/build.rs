fn main() {
    tauri_build::try_build(tauri_build::Attributes::new().app_manifest(
        tauri_build::AppManifest::new().commands(&[
            "show_window_system_menu",
            "open_external_url",
            "create_agent_http_request",
            "send_agent_http_request",
            "read_agent_http_body",
            "cancel_agent_http_request",
            "retry_agent_server",
            "get_agent_server_status",
            "retry_api_server",
            "get_api_server_status",
            "pick_workspace_folder",
            "get_workspace_display",
            "pick_knowledge_files",
            "save_knowledge_document",
            "pick_knowledge_chunk_image",
            "get_application_permission_profile",
            "set_application_permission_profile",
            "reset_application_permission_profile",
            "write_plugin_credential",
        ]),
    ))
    .expect("failed to build Tauri permissions");
}
