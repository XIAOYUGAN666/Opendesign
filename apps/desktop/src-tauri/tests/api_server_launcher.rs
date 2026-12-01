use desktop_core::backend::api::{development_api_server_command, sanitize_api_server_log_line};

#[test]
fn api_server_launcher_is_fixed_to_the_audited_uvicorn_command() {
    let command = development_api_server_command(8124);

    assert_eq!(command.program, "uv");
    assert_eq!(
        command.args,
        vec![
            "run",
            "--frozen",
            "uvicorn",
            "src.interfaces.api.main:app",
            "--loop",
            "src.interfaces.api.lifespan:uvicorn_selector_event_loop_factory",
            "--host",
            "127.0.0.1",
            "--port",
            "8124"
        ]
    );
    assert!(command.cwd.ends_with("apps/backend"));
    assert_eq!(
        sanitize_api_server_log_line("stdout", "Authorization: Bearer secret"),
        "[api-server][stdout] [REDACTED]"
    );
}
