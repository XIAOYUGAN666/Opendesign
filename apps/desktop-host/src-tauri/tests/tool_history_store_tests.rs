use std::fs;

use opendesign_desktop_host::services::tool_history_store::ToolHistoryStore;

#[test]
fn reads_latest_bounded_tool_history() {
    let temp = tempfile::tempdir().expect("temp");
    let path = temp.path().join("recent.json");
    fs::write(
        &path,
        r#"[
          {"id":"3","providerId":"dlubal-rfem-mcp_server","toolName":"tool.3","status":"complete","startedAt":"2026-06-21T00:00:03Z","durationMs":3,"risk":"read"},
          {"id":"2","providerId":"dlubal-rfem-mcp_server","toolName":"tool.2","status":"error","startedAt":"2026-06-21T00:00:02Z","durationMs":2,"risk":"write","error":"ValueError"},
          {"id":"1","providerId":"dlubal-rfem-mcp_server","toolName":"tool.1","status":"complete","startedAt":"2026-06-21T00:00:01Z","durationMs":1,"risk":"read"}
        ]"#,
    )
    .expect("history");

    let records = ToolHistoryStore::new(path).read_recent(2).expect("records");

    assert_eq!(records.len(), 2);
    assert_eq!(records[0].tool_name, "tool.3");
    assert_eq!(records[1].error.as_deref(), Some("ValueError"));
}

#[test]
fn missing_or_corrupt_history_returns_empty_list() {
    let temp = tempfile::tempdir().expect("temp");
    let path = temp.path().join("recent.json");
    let store = ToolHistoryStore::new(path.clone());
    assert!(store.read_recent(100).expect("missing history").is_empty());

    fs::write(path, "not-json").expect("corrupt history");
    assert!(store.read_recent(100).expect("corrupt history").is_empty());
}
