use std::{
    fs,
    path::{Path, PathBuf},
};

use serde_json::Value;

#[test]
fn plugin_ipc_is_limited_to_native_credential_input() {
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let entrypoint = fs::read_to_string(manifest.join("src/lib.rs")).unwrap();
    assert!(entrypoint.contains("credential_commands::write_plugin_credential"));
    for retired in [
        "list_plugins,",
        "install_plugin,",
        "set_plugin_enabled,",
        "pick_local_package,",
    ] {
        assert!(!entrypoint.contains(retired), "retired command: {retired}");
    }
}

const ALLOWED_RUST_SOURCE: [&str; 42] = [
    "src/backend.rs",
    "src/backend/development.rs",
    "src/backend/lifecycle.rs",
    "src/backend/agent/commands.rs",
    "src/backend/agent/http_transport.rs",
    "src/backend/agent/http_transport/tests.rs",
    "src/backend/agent/launcher.rs",
    "src/backend/agent/lifecycle.rs",
    "src/backend/agent.rs",
    "src/backend/agent/readiness.rs",
    "src/backend/agent/types.rs",
    "src/backend/api/commands.rs",
    "src/backend/api/launcher.rs",
    "src/backend/api/lifecycle.rs",
    "src/backend/api.rs",
    "src/backend/api/readiness.rs",
    "src/backend/api/types.rs",
    "src/execution.rs",
    "src/execution/launcher.rs",
    "src/lib.rs",
    "src/loopback_port.rs",
    "src/main.rs",
    "src/main_window.rs",
    "src/knowledge/api_contract_generated.rs",
    "src/knowledge/client.rs",
    "src/knowledge/commands.rs",
    "src/knowledge/dialog.rs",
    "src/knowledge/mod.rs",
    "src/knowledge/types.rs",
    "src/permission_profile/client.rs",
    "src/permission_profile/commands.rs",
    "src/permission_profile/mod.rs",
    "src/permission_profile/types.rs",
    "src/process_tree.rs",
    "src/plugins/credential_commands.rs",
    "src/plugins/credentials.rs",
    "src/plugins/mod.rs",
    "src/workspace/client.rs",
    "src/workspace/commands.rs",
    "src/workspace/dialog.rs",
    "src/workspace/mod.rs",
    "src/workspace/types.rs",
];

fn collect_rust_files(root: &Path, current: &Path, output: &mut Vec<String>) {
    for entry in fs::read_dir(current).expect("read Rust source directory") {
        let entry = entry.expect("read Rust source entry");
        let path = entry.path();
        if path.is_dir() {
            collect_rust_files(root, &path, output);
        } else if path.extension().and_then(|value| value.to_str()) == Some("rs") {
            let relative = path
                .strip_prefix(root)
                .expect("Rust path under source root")
                .to_string_lossy()
                .replace('\\', "/");
            output.push(relative);
        }
    }
}

#[test]
fn tauri_surface_matches_reviewed_local_commands() {
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let source_root = manifest.join("src");
    let mut actual = Vec::new();
    collect_rust_files(&manifest, &source_root, &mut actual);
    actual.sort();
    let mut expected = ALLOWED_RUST_SOURCE.map(str::to_string).to_vec();
    expected.sort();
    assert_eq!(actual, expected);

    let cargo_manifest =
        fs::read_to_string(manifest.join("Cargo.toml")).expect("read Cargo manifest");
    assert!(cargo_manifest.contains("autobins = false"));
    assert_eq!(
        cargo_manifest
            .matches("required-features = [\"build-tools\"]")
            .count(),
        1
    );
    assert!(manifest
        .join("tools/export_agent_http_contract.rs")
        .is_file());

    let config: Value = serde_json::from_str(
        &fs::read_to_string(manifest.join("tauri.conf.json")).expect("read Tauri config"),
    )
    .expect("parse Tauri config");
    assert_eq!(config["productName"], "OpenDesign");
    assert_eq!(config["mainBinaryName"], "OpenDesign");
    assert_eq!(config["identifier"], "ai.opendesign.desktop");
    assert_eq!(config["app"]["windows"][0]["title"], "OpenDesign");

    let capabilities: Value = serde_json::from_str(
        &fs::read_to_string(manifest.join("capabilities/default.json")).expect("read capabilities"),
    )
    .expect("parse capabilities");
    assert_eq!(
        capabilities["description"],
        "Default permissions for OpenDesign."
    );
    assert_eq!(
        capabilities["permissions"],
        serde_json::json!([
            "core:default",
            "core:window:allow-minimize",
            "core:window:allow-toggle-maximize",
            "core:window:allow-close",
            "core:window:allow-start-dragging",
            "allow-show-window-system-menu",
            "allow-open-external-url",
            "clipboard-manager:allow-read-text",
            "clipboard-manager:allow-write-text",
            "allow-retry-agent-server",
            "allow-get-agent-server-status",
            "allow-create-agent-http-request",
            "allow-send-agent-http-request",
            "allow-read-agent-http-body",
            "allow-cancel-agent-http-request",
            "allow-retry-api-server",
            "allow-get-api-server-status",
            "allow-pick-workspace-folder",
            "allow-get-workspace-display",
            "allow-open-workspace-folder",
            "allow-pick-knowledge-files",
            "allow-save-knowledge-document",
            "allow-pick-knowledge-chunk-image",
            "allow-get-application-permission-profile",
            "allow-set-application-permission-profile",
            "allow-reset-application-permission-profile",
            "allow-get-thread-permission-profile",
            "allow-set-thread-permission-profile",
            "allow-workspace-permission-rules",
            "allow-write-plugin-credential",
            "mcp-bridge:default"
        ])
    );

    let build = fs::read_to_string(manifest.join("build.rs")).expect("read build script");
    for command in [
        "retry_agent_server",
        "get_agent_server_status",
        "create_agent_http_request",
        "send_agent_http_request",
        "read_agent_http_body",
        "cancel_agent_http_request",
        "retry_api_server",
        "get_api_server_status",
        "pick_workspace_folder",
        "open_workspace_folder",
        "pick_knowledge_files",
        "save_knowledge_document",
        "pick_knowledge_chunk_image",
        "get_application_permission_profile",
        "set_application_permission_profile",
        "reset_application_permission_profile",
        "get_thread_permission_profile",
        "set_thread_permission_profile",
        "workspace_permission_rules",
        "write_plugin_credential",
    ] {
        assert!(build.contains(&format!("\"{command}\"")));
    }

    assert!(!manifest.join(".env.example").exists());
    let cargo = fs::read_to_string(manifest.join("Cargo.toml")).expect("read Cargo manifest");
    for dependency in ["anyhow", "chrono", "dotenvy"] {
        assert!(!cargo
            .lines()
            .any(|line| line.trim_start().starts_with(&format!("{dependency} ="))));
    }
    assert!(cargo.contains("getrandom ="));
    for forbidden_dependency in ["tauri-plugin-shell", "tauri-plugin-fs", "tauri-plugin-http"] {
        assert!(!cargo.contains(forbidden_dependency));
    }
    assert!(!capabilities["permissions"]
        .as_array()
        .expect("permissions array")
        .iter()
        .any(|permission| {
            permission == "dialog:allow-open"
                || permission
                    .as_str()
                    .is_some_and(|value| value.starts_with("http:"))
        }));

    let source = actual
        .iter()
        .map(|relative| fs::read_to_string(manifest.join(relative)).expect("read source"))
        .collect::<Vec<_>>()
        .join("\n");
    for forbidden in [
        concat!("stop_", "agent_server"),
        concat!("mcp", "_server"),
        "dotenvy",
        "tauri_plugin_shell",
        "tauri_plugin_fs",
        "tauri_plugin_http",
    ] {
        assert!(
            !source.contains(forbidden),
            "forbidden source token: {forbidden}"
        );
    }

    let api_types = fs::read_to_string(manifest.join("src/backend/api/types.rs"))
        .expect("read API Server token types");
    assert!(api_types.contains("pub(crate) struct TauriInternalApiToken(String);"));
    assert!(api_types.contains("TauriInternalApiToken([REDACTED])"));
    assert!(!api_types.contains("pub(crate) struct TauriInternalApiToken(String);\n\n#[derive"));

    let agent_types = fs::read_to_string(manifest.join("src/backend/agent/types.rs"))
        .expect("read Agent Server token types");
    assert!(agent_types.contains("pub struct AgentRuntimeAccessToken(String);"));
    assert!(agent_types.contains("AgentRuntimeAccessToken([REDACTED])"));
    assert!(!agent_types.contains("pub struct AgentRuntimeAccessToken(String);\n\n#[derive"));
    assert!(!source.contains("#[tauri::command]\npub async fn reconcile("));
    assert!(!source.contains("invoke_handler![]"));

    let entrypoint = fs::read_to_string(manifest.join("src/lib.rs")).expect("read entrypoint");
    for forbidden_command in [
        "stop_agent_server",
        "restart_agent_server",
        "agent_server_logs",
        "http_request",
        "run_shell",
        "read_file",
        "write_file",
        "consume_knowledge_drop_intent",
    ] {
        assert!(
            !entrypoint
                .split(|character: char| !character.is_alphanumeric() && character != '_')
                .any(|identifier| identifier == forbidden_command),
            "forbidden app command: {forbidden_command}"
        );
    }

    let api_launcher = fs::read_to_string(manifest.join("src/backend/api/launcher.rs"))
        .expect("read API Server launcher");
    assert!(!api_launcher.contains("AGENT_SERVER_RUNTIME_TOKEN"));
}

#[test]
fn mcp_bridge_is_localhost_only_and_debug_only() {
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));

    let config: Value = serde_json::from_str(
        &fs::read_to_string(manifest.join("tauri.conf.json")).expect("read Tauri config"),
    )
    .expect("parse Tauri config");
    assert_eq!(config["app"]["withGlobalTauri"], true);

    let capabilities: Value = serde_json::from_str(
        &fs::read_to_string(manifest.join("capabilities/default.json")).expect("read capabilities"),
    )
    .expect("parse capabilities");
    assert!(capabilities["permissions"]
        .as_array()
        .expect("permissions array")
        .iter()
        .any(|permission| permission == "mcp-bridge:default"));

    let cargo = fs::read_to_string(manifest.join("Cargo.toml")).expect("read Cargo manifest");
    assert!(cargo.contains("tauri-plugin-mcp-bridge = \"0.13\""));

    let source = fs::read_to_string(manifest.join("src/lib.rs")).expect("read Tauri entrypoint");
    let debug_gate = source
        .find("#[cfg(debug_assertions)]")
        .expect("MCP bridge must be debug-only");
    let registration = source
        .find("tauri_plugin_mcp_bridge::init_with_config")
        .expect("register MCP bridge plugin");
    assert!(debug_gate < registration);
    assert!(source.contains("tauri_plugin_mcp_bridge::Config::localhost_only()"));
}
