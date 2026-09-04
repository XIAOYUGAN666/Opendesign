use opendesign_desktop_host::agent_server::{
    development_agent_server_command, sanitize_agent_server_log_line,
};

#[test]
fn public_launcher_contract_is_available() {
    let command = development_agent_server_command(8123);
    assert_eq!(command.program, "uv");
    assert!(!command
        .args
        .iter()
        .any(|argument| argument == "--no-reload"));
    assert!(command.cwd.ends_with("apps/backend/agent-server"));
    assert_eq!(
        sanitize_agent_server_log_line("stdout", "token=secret"),
        "[agent-server][stdout] [REDACTED]"
    );
    let long = "界".repeat(2000);
    let safe_line = sanitize_agent_server_log_line("stdout", &long);
    let payload = safe_line.split_once("] ").expect("line prefix").1;
    assert!(payload.len() <= 4096);
    let marker_after_cap = format!("{}TOKEN=secret", "x".repeat(5000));
    assert_eq!(
        sanitize_agent_server_log_line("stdout", &marker_after_cap),
        "[agent-server][stdout] [REDACTED]"
    );
}
