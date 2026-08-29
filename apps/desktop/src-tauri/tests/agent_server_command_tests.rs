use opendesign_desktop_host::{
    commands::agent_server::AGENT_SERVER_LIFECYCLE_EVENT,
    domain::agent_server::{
        AgentServerConnection, AgentServerErrorCategory, AgentServerLifecycleSnapshot,
        AgentServerPublicError,
    },
    services::process_supervisor::agent_server_environment,
};
use serde_json::json;

#[test]
fn composition_root_registers_exact_agent_commands_and_one_lifecycle_state() {
    let source = include_str!("../src/lib.rs");
    let handler = source
        .split_once("tauri::generate_handler![")
        .expect("single invoke handler")
        .1
        .split_once("])")
        .expect("invoke handler terminator")
        .0;
    let registered = handler
        .split(',')
        .map(str::trim)
        .filter(|name| !name.is_empty())
        .collect::<Vec<_>>();

    for command in [
        "start_agent_server",
        "get_agent_server_status",
        "stop_agent_server",
    ] {
        assert_eq!(
            registered.iter().filter(|name| **name == command).count(),
            1,
            "{command} must be registered exactly once"
        );
    }
    assert_eq!(
        source
            .matches(".manage(AgentServerLifecycleState::from_launcher_result(config))")
            .count(),
        1
    );
}

#[test]
fn agent_server_commands_do_not_bootstrap_rfem_or_stringify_errors() {
    let source = include_str!("../src/commands/agent_server.rs");

    for forbidden in [
        "bootstrap_first_party_connector",
        "sync_agent_mcp_config_for_app",
        "default_rfem_package_dir",
        "RFEM_MCP_SERVER_ID",
        "OnceLock",
        "to_string()",
    ] {
        assert!(
            !source.contains(forbidden),
            "forbidden command coupling: {forbidden}"
        );
    }
    let status_adapter = source
        .split_once("pub async fn get_agent_server_status(")
        .expect("status command")
        .1
        .split_once("#[tauri::command]")
        .expect("status command terminator")
        .0;
    assert!(status_adapter.contains("tauri::State<'_, AgentServerLifecycleState>"));
    assert!(!status_adapter.contains("tauri::AppHandle"));
    assert!(!status_adapter.contains("tauri::Manager"));
}

#[test]
fn lifecycle_event_and_public_values_are_safe_camel_case_json() {
    assert_eq!(
        AGENT_SERVER_LIFECYCLE_EVENT,
        "opendesign://agent-server-lifecycle"
    );
    let ready = serde_json::to_value(AgentServerLifecycleSnapshot::Ready {
        connection: AgentServerConnection {
            agent_server_url: "http://127.0.0.1:2024".into(),
            assistant_id: "agent".into(),
        },
    })
    .expect("serialize ready event");
    assert_eq!(
        ready,
        json!({
            "phase": "ready",
            "connection": {
                "agentServerUrl": "http://127.0.0.1:2024",
                "assistantId": "agent"
            }
        })
    );

    for (category, serialized, retryable) in [
        (
            AgentServerErrorCategory::InvalidLauncherConfig,
            "invalidLauncherConfig",
            false,
        ),
        (AgentServerErrorCategory::SpawnFailed, "spawnFailed", true),
        (
            AgentServerErrorCategory::ReadinessTimeout,
            "readinessTimeout",
            true,
        ),
        (AgentServerErrorCategory::ServerExited, "serverExited", true),
        (
            AgentServerErrorCategory::ShutdownFailed,
            "shutdownFailed",
            true,
        ),
    ] {
        let value = serde_json::to_value(AgentServerPublicError {
            category,
            message: "Safe lifecycle message.".into(),
            retryable,
        })
        .expect("serialize public error");
        assert_eq!(
            value,
            json!({
                "category": serialized,
                "message": "Safe lifecycle message.",
                "retryable": retryable
            })
        );
        let serialized_value = value.to_string().to_ascii_lowercase();
        for forbidden in [
            "command",
            "cwd",
            "path",
            "environment",
            "controltoken",
            "secret",
        ] {
            assert!(!serialized_value.contains(forbidden));
        }
    }
}

#[test]
fn agent_server_environment_does_not_inject_legacy_desktop_state_paths() {
    let env = agent_server_environment();
    let old_registry_env = "OPENDESIGN_CAPABILITY".to_string() + "_REGISTRY_PATH";
    let old_runtime_env = "OPENDESIGN_TOOL_RUNTIME".to_string() + "_STATE_PATH";

    assert!(!env.contains_key(&old_registry_env));
    assert!(!env.contains_key(&old_runtime_env));
}
