use opendesign_desktop_host::services::agent_server_lifecycle::production_agent_server_command;
use std::path::Path;

#[test]
fn production_launcher_is_fixed_and_has_no_environment_override() {
    let command = production_agent_server_command("127.0.0.1", 2024);

    assert_eq!(command.program, "uv");
    assert_eq!(
        command.args,
        [
            "run",
            "langgraph",
            "dev",
            "--config",
            "langgraph.json",
            "--no-browser",
            "--no-reload",
            "--host",
            "127.0.0.1",
            "--port",
            "2024",
        ]
    );
    assert!(command
        .cwd
        .ends_with(Path::new("apps/backend/agent-server")));
}
