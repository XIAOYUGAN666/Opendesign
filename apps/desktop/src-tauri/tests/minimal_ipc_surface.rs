use std::{
    fs,
    path::{Path, PathBuf},
};

use serde_json::Value;

#[test]
fn generic_plugin_public_commands_use_the_existing_generic_owner() {
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let commands = fs::read_to_string(manifest.join("src/plugins/commands.rs")).unwrap();
    let handler = |name: &str| {
        commands
            .split(&format!("pub async fn {name}("))
            .nth(1)
            .unwrap_or_else(|| panic!("missing {name}"))
            .split("#[tauri::command]")
            .next()
            .unwrap()
    };
    for (name, owner) in [
        ("list_plugins", ".list_v3().await"),
        ("refresh_plugin_marketplace", ".refresh_marketplace().await"),
        ("get_plugin", ".get_v3(&package_id).await"),
        ("install_plugin", ".install_generic("),
        ("retry_plugin", ".retry_generic(request)"),
        ("uninstall_plugin", ".uninstall_generic(request)"),
    ] {
        assert!(handler(name).contains(owner), "{name} must call {owner}");
    }
    assert!(handler("set_plugin_enabled").contains(".set_enabled(request).await"));
    assert!(handler("set_plugin_skill_enabled").contains(".set_skill_enabled(request).await"));
    assert!(handler("list_plugin_skills").contains(".list_package_skills("));
    assert!(handler("read_plugin_skill").contains(".read_package_skill("));
    assert!(handler("set_plugin_config").contains(".set_configuration(request).await"));
    for name in ["get_plugin_operation", "cancel_plugin_operation"] {
        assert!(
            !handler(name).contains("try_into"),
            "{name} drops generic operations"
        );
    }
    let entrypoint = fs::read_to_string(manifest.join("src/lib.rs")).unwrap();
    let sink = entrypoint
        .split("manager.configure_operation_events")
        .nth(1)
        .unwrap()
        .split("start_servers_on_app_setup")
        .next()
        .unwrap();
    assert!(sink.contains("emit(\"plugin-operation\", operation)"));
    assert!(!sink.contains("try_from"));
    assert!(entrypoint.contains("set_plugin_enabled,"));
    assert!(commands.contains("PluginLifecycleHintV2 {"));
}

const ALLOWED_RUST_SOURCE: [&str; 87] = [
    "src/agent_server/client.rs",
    "src/agent_server/commands.rs",
    "src/agent_server/http_transport.rs",
    "src/agent_server/http_transport/tests.rs",
    "src/agent_server/launcher.rs",
    "src/agent_server/lifecycle.rs",
    "src/agent_server/mod.rs",
    "src/agent_server/readiness.rs",
    "src/agent_server/types.rs",
    "src/api_server/commands.rs",
    "src/api_server/launcher.rs",
    "src/api_server/lifecycle.rs",
    "src/api_server/mod.rs",
    "src/api_server/readiness.rs",
    "src/api_server/types.rs",
    "src/lib.rs",
    "src/loopback_port.rs",
    "src/main.rs",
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
    "src/plugins/acceptance.rs",
    "src/plugins/commands.rs",
    "src/plugins/dlubal_rfem/mod.rs",
    "src/plugins/dlubal_rfem/software.rs",
    "src/plugins/dlubal_rfem/software_windows.rs",
    "src/plugins/host/agent_connection.rs",
    "src/plugins/host/agent_contract_generated.rs",
    "src/plugins/host/agent_contract_validation.rs",
    "src/plugins/host/catalog.rs",
    "src/plugins/host/configuration.rs",
    "src/plugins/host/connection_coordinator.rs",
    "src/plugins/host/connection_coordinator_tests.rs",
    "src/plugins/host/connector_control.rs",
    "src/plugins/host/connector_control_tests.rs",
    "src/plugins/host/connector_events.rs",
    "src/plugins/host/connector_transport.rs",
    "src/plugins/host/connector_transport_tests.rs",
    "src/plugins/host/credential_store.rs",
    "src/plugins/host/diagnostics.rs",
    "src/plugins/host/download.rs",
    "src/plugins/host/installer.rs",
    "src/plugins/host/manifest.rs",
    "src/plugins/host/marketplace.rs",
    "src/plugins/host/mod.rs",
    "src/plugins/host/native_peer.rs",
    "src/plugins/host/process.rs",
    "src/plugins/host/routines.rs",
    "src/plugins/host/runtime.rs",
    "src/plugins/host/secrets.rs",
    "src/plugins/host/snapshot.rs",
    "src/plugins/host/software_connection.rs",
    "src/plugins/host/software_connection_tests.rs",
    "src/plugins/host/trust.rs",
    "src/plugins/host/types.rs",
    "src/plugins/local_skill_package.rs",
    "src/plugins/manager.rs",
    "src/plugins/manager_installed_tests.rs",
    "src/plugins/mod.rs",
    "src/plugins/operation.rs",
    "src/plugins/presentation.rs",
    "src/plugins/rhino/bridge_control.rs",
    "src/plugins/rhino/mod.rs",
    "src/plugins/rhino/software.rs",
    "src/plugins/rhino/state.rs",
    "src/plugins/rhino/yak.rs",
    "src/plugins/skill_preferences.rs",
    "src/skills/agent_connection.rs",
    "src/skills/agent_contract_generated.rs",
    "src/plugins/skill_files.rs",
    "src/skills/package_publisher.rs",
    "src/skills/mod.rs",
    "src/skills/snapshot.rs",
    "src/skills/types.rs",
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
        2
    );
    for tool in ["export_plugin_contract.rs", "export_agent_http_contract.rs"] {
        assert!(manifest.join("tools").join(tool).is_file());
    }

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
            "allow-pick-knowledge-files",
            "allow-save-knowledge-document",
            "allow-pick-knowledge-chunk-image",
            "allow-get-application-permission-profile",
            "allow-set-application-permission-profile",
            "allow-reset-application-permission-profile",
            "allow-list-plugins",
            "allow-refresh-plugin-marketplace",
            "allow-get-plugin",
            "allow-read-plugin-asset",
            "allow-open-plugin-link",
            "allow-install-plugin",
            "allow-update-plugin-generic",
            "allow-purge-plugin",
            "allow-retry-plugin",
            "allow-cancel-plugin-operation",
            "allow-get-plugin-operation",
            "allow-set-plugin-config",
            "allow-set-plugin-enabled",
            "allow-set-plugin-skill-enabled",
            "allow-list-plugin-skills",
            "allow-list-package-skill-references",
            "allow-read-plugin-skill",
            "allow-pick-local-package",
            "allow-list-local-packages",
            "allow-preview-local-candidate",
            "allow-cancel-local-candidate",
            "allow-confirm-local-package",
            "allow-reconcile-local-confirmation",
            "allow-set-local-package-enabled",
            "allow-set-local-skill-enabled",
            "allow-read-local-skill",
            "allow-uninstall-local-package",
            "allow-reconcile-local-package",
            "allow-list-available-skill-packages",
            "allow-install-official-skill-package",
            "allow-list-official-skill-operations",
            "allow-update-official-skill-package",
            "allow-preview-available-skill",
            "allow-get-plugin-configuration",
            "allow-connect-plugin",
            "allow-set-plugin-secret",
            "allow-delete-plugin-secret",
            "allow-uninstall-plugin",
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
        "pick_knowledge_files",
        "save_knowledge_document",
        "pick_knowledge_chunk_image",
        "get_application_permission_profile",
        "set_application_permission_profile",
        "reset_application_permission_profile",
        "list_plugins",
        "refresh_plugin_marketplace",
        "get_plugin",
        "install_plugin",
        "update_plugin_generic",
        "purge_plugin",
        "retry_plugin",
        "cancel_plugin_operation",
        "get_plugin_operation",
        "set_plugin_config",
        "set_plugin_enabled",
        "set_plugin_skill_enabled",
        "list_plugin_skills",
        "list_package_skill_references",
        "read_plugin_skill",
        "pick_local_package",
        "list_local_packages",
        "preview_local_candidate",
        "cancel_local_candidate",
        "confirm_local_package",
        "reconcile_local_confirmation",
        "set_local_package_enabled",
        "set_local_skill_enabled",
        "read_local_skill",
        "uninstall_local_package",
        "reconcile_local_package",
        "list_available_skill_packages",
        "install_official_skill_package",
        "update_official_skill_package",
        "preview_available_skill",
        "get_plugin_configuration",
        "connect_plugin",
        "set_plugin_secret",
        "delete_plugin_secret",
        "uninstall_plugin",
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

    let api_types = fs::read_to_string(manifest.join("src/api_server/types.rs"))
        .expect("read API Server token types");
    assert!(api_types.contains("pub(crate) struct TauriInternalApiToken(String);"));
    assert!(api_types.contains("TauriInternalApiToken([REDACTED])"));
    assert!(!api_types.contains("pub(crate) struct TauriInternalApiToken(String);\n\n#[derive"));

    let agent_types = fs::read_to_string(manifest.join("src/agent_server/types.rs"))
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

    let api_launcher = fs::read_to_string(manifest.join("src/api_server/launcher.rs"))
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
