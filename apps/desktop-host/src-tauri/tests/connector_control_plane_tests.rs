use std::fs;

use opendesign_desktop_host::{
    domain::mcp_server::McpVisibleToolsSnapshot,
    services::{
        agent_mcp_config::{remove_agent_mcp_connection, write_agent_mcp_connection},
        connector_instance_registry::{
            ensure_connector_instance_id, load_connector_instance_registry,
            mark_connector_bootstrap_completed, remove_connector_instance_id,
        },
    },
};

const RFEM_SERVER_ID: &str = "dlubal-rfem-mcp_server";

#[test]
fn ensure_instance_id_is_stable_until_removed() {
    let directory = tempfile::tempdir().expect("temp directory");
    let first = ensure_connector_instance_id(directory.path(), RFEM_SERVER_ID).expect("first id");
    let second = ensure_connector_instance_id(directory.path(), RFEM_SERVER_ID).expect("second id");

    assert_eq!(first, second);
    assert!(first.starts_with("ci_"));
    assert_eq!(first.len(), 35);
}

#[test]
fn removing_then_ensuring_creates_a_new_instance_id() {
    let directory = tempfile::tempdir().expect("temp directory");
    let first = ensure_connector_instance_id(directory.path(), RFEM_SERVER_ID).expect("first id");

    remove_connector_instance_id(directory.path(), RFEM_SERVER_ID).expect("remove id");
    let second = ensure_connector_instance_id(directory.path(), RFEM_SERVER_ID).expect("second id");

    assert_ne!(first, second);
}

#[test]
fn completed_bootstrap_does_not_reinstall_a_removed_connector() {
    let directory = tempfile::tempdir().expect("temp directory");
    let first = ensure_connector_instance_id(directory.path(), RFEM_SERVER_ID).expect("first id");
    mark_connector_bootstrap_completed(directory.path()).expect("mark bootstrap complete");

    remove_connector_instance_id(directory.path(), RFEM_SERVER_ID).expect("remove id");
    let registry = load_connector_instance_registry(directory.path()).expect("registry");

    assert!(registry.bootstrap_completed);
    assert!(!registry.instances.values().any(|value| value == &first));
}

#[test]
fn mcp_config_contains_only_official_loopback_connection_fields() {
    let directory = tempfile::tempdir().expect("temp directory");
    let path = directory.path().join(".mcp.json");
    let connector_instance_id = "ci_0123456789abcdef0123456789abcdef";

    write_agent_mcp_connection(&path, connector_instance_id, "http://127.0.0.1:8765/mcp")
        .expect("write config");

    let value: serde_json::Value =
        serde_json::from_str(&fs::read_to_string(&path).expect("read config")).expect("json");
    let connection = &value["mcpServers"][connector_instance_id];
    assert_eq!(connection["type"], "http");
    assert_eq!(connection["url"], "http://127.0.0.1:8765/mcp");
    assert_eq!(connection.as_object().expect("connection object").len(), 2);

    remove_agent_mcp_connection(&path, connector_instance_id).expect("remove config");
    let value: serde_json::Value =
        serde_json::from_str(&fs::read_to_string(&path).expect("read config")).expect("json");
    assert!(value["mcpServers"].get(connector_instance_id).is_none());
}

#[test]
fn visible_tool_annotations_survive_deserialization() {
    let snapshot: McpVisibleToolsSnapshot = serde_json::from_value(serde_json::json!({
        "serverId": RFEM_SERVER_ID,
        "tools": [{
            "key": "tool:run_rfem_script",
            "name": "run_rfem_script",
            "tags": [],
            "enabled": true,
            "annotations": {
                "readOnlyHint": false,
                "destructiveHint": true
            }
        }]
    }))
    .expect("visible tools snapshot");

    assert_eq!(snapshot.tools[0].annotations["readOnlyHint"], false);
    assert_eq!(snapshot.tools[0].annotations["destructiveHint"], true);
}
