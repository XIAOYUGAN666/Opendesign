pub mod agent_server;
pub mod api_server;
pub mod knowledge;
mod loopback_port;
mod main_window;
pub mod permission_profile;
mod plugins;
mod process_tree;
pub mod workspace;

use agent_server::{
    commands::{get_agent_server_status, retry_agent_server},
    http_transport::{
        cancel_agent_http_request, create_agent_http_request, read_agent_http_body,
        send_agent_http_request,
    },
    AgentServerApiToken, AgentServerLifecycleState, ApiServerEndpoint,
};
use api_server::{
    commands::{get_api_server_status, retry_api_server},
    ApiServerLifecycleState,
};
use knowledge::{pick_knowledge_chunk_image, pick_knowledge_files, save_knowledge_document};
use permission_profile::commands::{
    get_application_permission_profile, reset_application_permission_profile,
    set_application_permission_profile,
};
use tauri::Manager;
use workspace::{get_workspace_display, pick_workspace_folder};

fn start_servers_on_app_setup(app: &tauri::AppHandle) {
    let app_handle = app.clone();
    tauri::async_runtime::spawn(async move {
        let api_server = app_handle.state::<ApiServerLifecycleState>();
        let api_result = api_server.start_on_app_setup(&app_handle).await;
        let api_endpoint = api_result
            .as_ref()
            .ok()
            .and_then(|connection| ApiServerEndpoint::parse(connection.endpoint()).ok());
        let api_agent_token: Option<AgentServerApiToken> = api_endpoint
            .as_ref()
            .and_then(|_| api_server.agent_access_token().ok().map(Into::into));
        if let Err(error) = api_result.as_ref() {
            eprintln!("[api-server][startup] {:?}", error.category);
        }
        let agent_server = app_handle.state::<AgentServerLifecycleState>();
        let agent_result = agent_server
            .start_on_app_setup(&app_handle, api_endpoint, api_agent_token)
            .await;
        if let Err(error) = agent_result.as_ref() {
            eprintln!("[agent-server][startup] {:?}", error.category);
        }
    });
}

fn cleanup_agent_server_on_exit(app: &tauri::AppHandle) {
    let lifecycle = app.state::<AgentServerLifecycleState>();
    if let Err(error) = tauri::async_runtime::block_on(lifecycle.shutdown_for_exit()) {
        eprintln!("[agent-server][shutdown] {error}");
    }
}

fn cleanup_api_server_on_exit(app: &tauri::AppHandle) {
    let lifecycle = app.state::<ApiServerLifecycleState>();
    tauri::async_runtime::block_on(lifecycle.shutdown_for_exit());
}

pub fn run() {
    let builder = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(
            tauri_plugin_opener::Builder::new()
                .open_js_links_on_click(false)
                .build(),
        )
        .plugin(tauri_plugin_clipboard_manager::init());

    #[cfg(debug_assertions)]
    let builder = builder.plugin(tauri_plugin_mcp_bridge::init_with_config(
        tauri_plugin_mcp_bridge::Config::localhost_only(),
    ));

    let app = builder
        .manage(AgentServerLifecycleState::new())
        .manage(ApiServerLifecycleState::new())
        .on_window_event(|window, event| {
            if matches!(event, tauri::WindowEvent::Destroyed) {
                window
                    .state::<AgentServerLifecycleState>()
                    .http_transport()
                    .cancel_window(window.label());
            }
        })
        .setup(|app| {
            main_window::create(app)?;
            start_servers_on_app_setup(app.handle());
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            main_window::show_window_system_menu,
            main_window::open_external_url,
            create_agent_http_request,
            send_agent_http_request,
            read_agent_http_body,
            cancel_agent_http_request,
            retry_agent_server,
            get_agent_server_status,
            retry_api_server,
            get_api_server_status,
            pick_workspace_folder,
            get_workspace_display,
            pick_knowledge_files,
            save_knowledge_document,
            pick_knowledge_chunk_image,
            get_application_permission_profile,
            set_application_permission_profile,
            reset_application_permission_profile,
            crate::plugins::credential_commands::write_plugin_credential
        ])
        .build(tauri::generate_context!())
        .expect("failed to build OpenDesign");

    app.run(|app, event| {
        if matches!(event, tauri::RunEvent::Exit) {
            cleanup_agent_server_on_exit(app);
            cleanup_api_server_on_exit(app);
        }
    });
}
