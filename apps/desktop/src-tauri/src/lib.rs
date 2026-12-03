pub mod backend;
mod execution;
pub mod knowledge;
mod loopback_port;
mod main_window;
pub mod permission_profile;
mod plugins;
mod process_tree;
pub mod workspace;

use backend::agent::{
    commands::{get_agent_server_status, retry_agent_server},
    http_transport::{
        cancel_agent_http_request, create_agent_http_request, read_agent_http_body,
        send_agent_http_request,
    },
    AgentServerLifecycleState,
};
use backend::api::{
    commands::{get_api_server_status, retry_api_server},
    ApiServerLifecycleState,
};
use knowledge::{pick_knowledge_chunk_image, pick_knowledge_files, save_knowledge_document};
use permission_profile::commands::{
    get_application_permission_profile, get_thread_permission_profile,
    reset_application_permission_profile, set_application_permission_profile,
    set_thread_permission_profile, workspace_permission_rules,
};
use tauri::Manager;
use workspace::{get_workspace_display, open_workspace_folder, pick_workspace_folder};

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

    #[cfg(windows)]
    let builder = builder.manage(execution::ExecutionRunner::default());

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
            backend::start(app.handle());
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
            open_workspace_folder,
            pick_knowledge_files,
            save_knowledge_document,
            pick_knowledge_chunk_image,
            get_application_permission_profile,
            set_application_permission_profile,
            reset_application_permission_profile,
            get_thread_permission_profile,
            set_thread_permission_profile,
            workspace_permission_rules,
            crate::plugins::credential_commands::write_plugin_credential
        ])
        .build(tauri::generate_context!())
        .expect("failed to build OpenDesign");

    app.run(|app, event| {
        if matches!(event, tauri::RunEvent::Exit) {
            backend::shutdown(app);
        }
    });
}
