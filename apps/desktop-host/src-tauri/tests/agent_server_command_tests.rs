use std::path::PathBuf;

use opendesign_desktop_host::services::process_supervisor::{
    agent_server_environment, AgentServerRuntimePaths,
};

#[test]
fn agent_server_environment_uses_official_mcp_config_path() {
    let paths = AgentServerRuntimePaths {
        mcp_server_config_path: PathBuf::from("C:/OpenDesign/mcp-server-config/current.json"),
    };

    let env = agent_server_environment(&paths);
    let old_registry_env = "OPENDESIGN_CAPABILITY".to_string() + "_REGISTRY_PATH";
    let old_runtime_env = "OPENDESIGN_TOOL_RUNTIME".to_string() + "_STATE_PATH";

    assert_eq!(
        env.get("OPENDESIGN_MCP_SERVER_CONFIG_PATH"),
        Some(&"C:/OpenDesign/mcp-server-config/current.json".to_string())
    );
    assert!(!env.contains_key(&old_registry_env));
    assert!(!env.contains_key(&old_runtime_env));
}
