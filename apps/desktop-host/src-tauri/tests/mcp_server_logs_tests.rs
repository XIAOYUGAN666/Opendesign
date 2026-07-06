use opendesign_desktop_host::services::mcp_server_logs::{
    append_mcp_server_log, clear_mcp_server_logs, list_mcp_server_logs,
};

#[test]
fn mcp_server_logs_are_scoped_ordered_and_clearable() {
    clear_mcp_server_logs("server-a");
    clear_mcp_server_logs("server-b");

    let first = append_mcp_server_log("server-a", "lifecycle", "starting");
    let second = append_mcp_server_log("server-a", "stdout", "ready");
    append_mcp_server_log("server-b", "stderr", "other");

    let logs = list_mcp_server_logs("server-a");

    assert_eq!(logs, vec![first.clone(), second.clone()]);
    assert_eq!(first.sequence, 1);
    assert_eq!(second.sequence, 2);
    assert_eq!(first.server_id, "server-a");
    assert_eq!(first.stream, "lifecycle");
    assert_eq!(second.stream, "stdout");
    assert_eq!(second.message, "ready");

    clear_mcp_server_logs("server-a");

    assert!(list_mcp_server_logs("server-a").is_empty());
    assert_eq!(list_mcp_server_logs("server-b").len(), 1);
}
