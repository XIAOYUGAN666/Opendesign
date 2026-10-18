pub mod agent_server;
pub mod api_server;
pub mod knowledge;
mod loopback_port;
pub mod permission_profile;
pub mod plugins;
mod process_tree;
pub mod skills;
pub mod workspace;

use agent_server::{
    commands::{get_agent_server_status, retry_agent_server},
    AgentServerApiToken, AgentServerLifecycleState, ApiServerEndpoint,
};
use api_server::{
    commands::{get_api_server_status, retry_api_server},
    ApiServerLifecycleState,
};
use knowledge::pick_knowledge_files;
use permission_profile::commands::{
    get_application_permission_profile, reset_application_permission_profile,
    set_application_permission_profile,
};
use plugins::{
    commands::{
        activate_plugin_update, cancel_plugin_operation, delete_plugin_secret,
        export_plugin_diagnostics, get_plugin, get_plugin_configuration, get_plugin_operation,
        install_plugin, list_plugins, purge_plugin, reassign_plugin_port, refresh_plugin,
        refresh_plugin_marketplace, retry_plugin, set_plugin_config, set_plugin_enabled,
        set_plugin_secret, start_plugin, stop_plugin, uninstall_plugin, uninstall_plugin_generic,
        update_plugin_generic, verify_plugin_connection,
    },
    manager::PluginManagerState,
};
use skills::commands::{
    confirm_local_skill_trust, get_skill, install_skill, list_skills, pick_skill_folder,
    read_skill_file, reconcile_skills, uninstall_skill, SkillManagerState,
};
use tauri::{Emitter, Manager};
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
        if agent_result.is_ok() {
            if let Ok(manager) = app_handle.state::<SkillManagerState>().manager() {
                if let Ok(pending) = manager.pending_uninstalls() {
                    for (id, revision) in pending {
                        if let Err(error) = manager.ack_uninstall(&id, revision) {
                            eprintln!(
                                "[skills][startup] pending uninstall cleanup: {}",
                                error.category
                            );
                        }
                    }
                }
            }
            if let (Ok(client), Ok(manager)) = (
                agent_server.plugin_runtime_client().await,
                app_handle.state::<PluginManagerState>().manager(),
            ) {
                let event_app = app_handle.clone();
                manager
                    .configure_agent(
                        client,
                        std::sync::Arc::new(move |hint| {
                            let _ = event_app.emit(
                                "plugin-lifecycle",
                                plugins::host::types::PluginLifecycleHintV2 {
                                    package_id: hint.package_id,
                                    revision: hint.revision,
                                    operation_id: hint.operation_id,
                                },
                            );
                        }),
                    )
                    .await;
            }
        }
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

fn cleanup_plugins_on_exit(app: &tauri::AppHandle) {
    if let Ok(manager) = app.state::<PluginManagerState>().manager() {
        tauri::async_runtime::block_on(manager.shutdown());
    }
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
        .manage(PluginManagerState::default())
        .manage(SkillManagerState::default())
        .setup(|app| {
            let skill_resources = app
                .path()
                .resolve("resources/skills", tauri::path::BaseDirectory::Resource)?;
            let skill_data = app.path().app_data_dir()?.join("skills");
            if let Err(error) = app
                .state::<SkillManagerState>()
                .initialize(skill_resources, skill_data)
            {
                eprintln!("[skills][startup] {}", error.category);
            }
            #[cfg(not(all(feature = "plugin-acceptance", debug_assertions)))]
            {
                let plugin_root = app.path().app_data_dir()?.join("plugins");
                app.state::<PluginManagerState>()
                    .initialize(&plugin_root)
                    .map_err(|error| format!("plugin manager initialization failed: {error:?}"))?;
            }
            #[cfg(all(feature = "plugin-acceptance", debug_assertions))]
            {
                app.state::<PluginManagerState>()
                    .initialize_acceptance()
                    .map_err(|error| {
                        format!("candidate acceptance initialization failed: {error:?}")
                    })?;
                if let Some(window) = app.get_webview_window("main") {
                    window.set_title("OpenDesign — 插件候选验收（临时签名）")?;
                }
            }
            let manager = app
                .state::<PluginManagerState>()
                .manager()
                .map_err(|error| format!("plugin manager state unavailable: {error:?}"))?;
            if let Ok(skills) = app.state::<SkillManagerState>().manager() {
                skills
                    .bind_plugins(&manager)
                    .map_err(|error| error.category)?;
                manager
                    .bind_skills(&skills)
                    .map_err(|error| format!("skill source binding failed: {error:?}"))?;
            }
            let operation_app = app.handle().clone();
            manager.configure_operation_events(std::sync::Arc::new(move |operation| {
                let _ = operation_app.emit("plugin-operation", operation);
            }));
            let market_app = app.handle().clone();
            tauri::async_runtime::spawn(async move {
                if let Err(error) = manager.refresh_marketplace().await {
                    eprintln!("[plugins][marketplace] {error:?}");
                }
                // Startup and failed refreshes retain the same cached/installed
                // owner; authenticated trust changes still invalidate UI views.
                if let Ok(plugins) = manager.list() {
                    for plugin in plugins {
                        let _ = market_app.emit(
                            "plugin-lifecycle",
                            plugins::host::types::PluginLifecycleHintV2 {
                                package_id: plugin.package_id,
                                revision: plugin.revision,
                                operation_id: plugin.operation_id,
                            },
                        );
                    }
                }
            });
            start_servers_on_app_setup(app.handle());
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            retry_agent_server,
            get_agent_server_status,
            retry_api_server,
            get_api_server_status,
            pick_workspace_folder,
            get_workspace_display,
            pick_knowledge_files,
            get_application_permission_profile,
            set_application_permission_profile,
            reset_application_permission_profile,
            list_plugins,
            refresh_plugin_marketplace,
            get_plugin,
            install_plugin,
            update_plugin_generic,
            uninstall_plugin_generic,
            purge_plugin,
            refresh_plugin,
            retry_plugin,
            cancel_plugin_operation,
            get_plugin_operation,
            set_plugin_config,
            set_plugin_enabled,
            get_plugin_configuration,
            verify_plugin_connection,
            set_plugin_secret,
            delete_plugin_secret,
            start_plugin,
            stop_plugin,
            reassign_plugin_port,
            activate_plugin_update,
            uninstall_plugin,
            export_plugin_diagnostics,
            list_skills,
            get_skill,
            read_skill_file,
            pick_skill_folder,
            install_skill,
            confirm_local_skill_trust,
            uninstall_skill,
            reconcile_skills
        ])
        .build(tauri::generate_context!())
        .expect("failed to build OpenDesign");

    app.run(|app, event| {
        if matches!(event, tauri::RunEvent::Exit) {
            cleanup_plugins_on_exit(app);
            cleanup_agent_server_on_exit(app);
            cleanup_api_server_on_exit(app);
        }
    });
}
