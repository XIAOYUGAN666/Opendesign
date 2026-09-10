pub mod agent_server;
pub mod api_server;
mod loopback_port;
mod process_tree;
mod project_migration;
pub mod workspace;

use agent_server::{
    commands::{get_agent_server_status, retry_agent_server},
    AgentServerApiToken, AgentServerLifecycleState, ApiServerEndpoint,
};
use api_server::{
    commands::{get_api_server_status, retry_api_server},
    ApiServerLifecycleState,
};
use project_migration::{MigrationTriggerOutcome, ProjectMigrationStartup};
use tauri::Manager;
use workspace::pick_workspace_folder;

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
        let api_ready = api_result.is_ok() && api_agent_token.is_some();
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

        if api_ready {
            if let Ok(connection) = agent_result.as_ref() {
                let migration = app_handle.state::<ProjectMigrationStartup>();
                let outcome = migration
                    .trigger_when_ready(
                        true,
                        Some(connection.agent_server_url.clone()),
                        agent_server.migration_access_token().ok(),
                    )
                    .await;
                log_migration_outcome("startup", outcome);
            }
        }
    });
}

fn log_migration_outcome(context: &str, outcome: MigrationTriggerOutcome) {
    if matches!(
        outcome,
        MigrationTriggerOutcome::Failed(_) | MigrationTriggerOutcome::Cancelled
    ) {
        eprintln!("[project-migration][{context}] trigger did not complete");
    }
}

fn cleanup_agent_server_on_exit(app: &tauri::AppHandle) {
    let migration = app.state::<ProjectMigrationStartup>();
    tauri::async_runtime::block_on(migration.cancel_for_exit());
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
    let builder = tauri::Builder::default().plugin(tauri_plugin_dialog::init());

    #[cfg(debug_assertions)]
    let builder = builder.plugin(tauri_plugin_mcp_bridge::init_with_config(
        tauri_plugin_mcp_bridge::Config::localhost_only(),
    ));

    let app = builder
        .manage(AgentServerLifecycleState::new())
        .manage(ApiServerLifecycleState::new())
        .manage(ProjectMigrationStartup::new().expect("create project migration client"))
        .setup(|app| {
            start_servers_on_app_setup(app.handle());
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            retry_agent_server,
            get_agent_server_status,
            retry_api_server,
            get_api_server_status,
            pick_workspace_folder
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
