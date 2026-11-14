#![cfg(windows)]

#[path = "../src/plugins/credentials.rs"]
mod credentials;

#[test]
fn slot_matches_agent_encoding() {
    assert_eq!(
        credentials::slot_target("source", "package", "key"),
        "plugin-runtime/slot/a41c44e74f3e1b205f18e5cdf07b9d098f0b4e1237a94e65e8606d6d9ef9d015"
    );
}

#[test]
fn disposable_slot_can_be_saved_and_cleared() {
    let package = format!("test-{}", uuid::Uuid::new_v4());
    let value = zeroize::Zeroizing::new(b"test credential".to_vec());
    let saved = credentials::write_slot("test", &package, "key", value);
    let agent = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../backend/agent-server");
    let read = std::process::Command::new(agent.join(".venv/Scripts/python.exe"))
        .current_dir(&agent)
        .args([
            "-c",
            "import sys; from app.agent.plugin_runtime.mcp.credentials import read_slot; assert read_slot('test', sys.argv[1], 'key') == b'test credential'",
            &package,
        ])
        .status();
    let removed = credentials::delete_slot("test", &package, "key");
    saved.expect("save disposable credential");
    removed.expect("remove disposable credential");
    assert!(read.expect("Agent interpreter").success());
}
