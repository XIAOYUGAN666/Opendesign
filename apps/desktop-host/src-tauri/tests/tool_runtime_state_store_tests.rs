use opendesign_desktop_host::services::{
    tool_registry_store::ToolRegistryStore, tool_runtime_state_store::ToolRuntimeStateStore,
};

#[test]
fn runtime_state_projects_builtin_tools_from_registry() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_store = ToolRegistryStore::new(temp_dir.path().join("registry.json"));
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));

    let registry = registry_store.read_or_default().expect("registry");
    let runtime = runtime_store
        .read_or_project_from_registry(&registry)
        .expect("runtime state");

    assert_eq!(runtime.version, 1);
    assert_eq!(runtime.providers.len(), registry.providers.len());
    assert!(runtime.tools.iter().any(|tool| {
        tool.tool_name == "web_search"
            && tool.capability_id == "web_search"
            && tool.provider_id == "opendesign-agent-native"
            && tool.ui.placement.as_deref() == Some("toolbar")
    }));
}

#[test]
fn runtime_tool_toggle_persists_without_rewriting_registry() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_store = ToolRegistryStore::new(temp_dir.path().join("registry.json"));
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));
    let registry = registry_store.read_or_default().expect("registry");
    runtime_store
        .read_or_project_from_registry(&registry)
        .expect("initial runtime");

    let runtime = runtime_store
        .set_tool_enabled("opendesign-agent-native", "web_search", true)
        .expect("enable runtime tool");

    assert_eq!(runtime.revision, 2);
    assert!(
        runtime
            .tools
            .iter()
            .find(|tool| tool.tool_name == "web_search")
            .expect("web search runtime")
            .enabled
    );
    assert!(
        !registry_store
            .read_or_default()
            .expect("registry after runtime toggle")
            .tools
            .iter()
            .find(|tool| tool.name == "web_search")
            .expect("registry web search")
            .enabled
    );
}
