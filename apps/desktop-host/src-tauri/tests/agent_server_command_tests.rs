use std::path::PathBuf;

use opendesign_desktop_host::services::process_supervisor::{
    agent_server_environment, AgentServerRuntimePaths,
};

#[test]
fn agent_server_environment_uses_governance_runtime_paths() {
    let paths = AgentServerRuntimePaths {
        capability_registry_path: PathBuf::from("C:/OpenDesign/capability-registry/current.json"),
        tool_runtime_state_path: PathBuf::from("C:/OpenDesign/tool-runtime-state/current.json"),
    };

    let env = agent_server_environment(&paths);

    assert_eq!(
        env.get("OPENDESIGN_CAPABILITY_REGISTRY_PATH"),
        Some(&"C:/OpenDesign/capability-registry/current.json".to_string())
    );
    assert_eq!(
        env.get("OPENDESIGN_TOOL_RUNTIME_STATE_PATH"),
        Some(&"C:/OpenDesign/tool-runtime-state/current.json".to_string())
    );
    assert!(!env.contains_key("OPENDESIGN_TOOL_REGISTRY_PATH"));
}
