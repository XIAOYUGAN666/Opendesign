use desktop_core::agent_server::{
    development_agent_server_command, sanitize_agent_server_log_line, ApiServerEndpoint,
};

#[test]
fn public_launcher_contract_is_available() {
    let endpoint = ApiServerEndpoint::parse("http://127.0.0.1:8124").expect("loopback endpoint");
    let command = development_agent_server_command(8123, Some(endpoint));
    #[cfg(windows)]
    assert!(command.program.ends_with("python.exe"));
    #[cfg(not(windows))]
    assert!(command.program.ends_with("python"));
    assert_eq!(&command.args[..3], ["-m", "langgraph_cli", "dev"]);
    assert!(!command
        .args
        .iter()
        .any(|argument| argument == "--no-reload"));
    assert!(command.cwd.ends_with("apps/backend/agent-server"));
    assert!(command
        .environment
        .iter()
        .any(|(key, value)| key == "API_SERVER_URL" && value == "http://127.0.0.1:8124"));
    assert!(command
        .environment
        .iter()
        .any(|(key, value)| key == "AGENT_SERVER_STATE_DIR" && value.ends_with(".langgraph_api")));
    assert!(command.environment.iter().all(|(key, _)| {
        !matches!(
            key.as_str(),
            "API_SERVER_PUBLIC_TOKEN"
                | "API_SERVER_TAURI_TOKEN"
                | "API_SERVER_DATA_DIR"
                | "DATABASE_URL"
        )
    }));
    assert!(development_agent_server_command(8123, None)
        .environment
        .iter()
        .all(|(key, _)| key != "API_SERVER_URL"));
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
