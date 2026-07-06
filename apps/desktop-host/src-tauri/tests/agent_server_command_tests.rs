use opendesign_desktop_host::services::process_supervisor::agent_server_environment;

#[test]
fn agent_server_environment_does_not_inject_desktop_mcp_config_path() {
    let env = agent_server_environment();
    let old_registry_env = "OPENDESIGN_CAPABILITY".to_string() + "_REGISTRY_PATH";
    let old_runtime_env = "OPENDESIGN_TOOL_RUNTIME".to_string() + "_STATE_PATH";

    assert!(!env.contains_key("OPENDESIGN_MCP_SERVER_CONFIG_PATH"));
    assert!(!env.contains_key(&old_registry_env));
    assert!(!env.contains_key(&old_runtime_env));
}
