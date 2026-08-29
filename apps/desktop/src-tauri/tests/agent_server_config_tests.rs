use opendesign_desktop_host::domain::agent_server::{
    AgentServerErrorCategory, AgentServerLauncherConfig, AgentServerLifecycleSnapshot,
    AgentServerPublicError,
};

fn assert_invalid(result: Result<AgentServerLauncherConfig, AgentServerPublicError>) {
    let error = result.expect_err("launcher values should be rejected");
    assert_eq!(
        error.category,
        AgentServerErrorCategory::InvalidLauncherConfig
    );
    assert!(!error.retryable);
}

#[test]
fn accepts_the_supported_loopback_launcher_shape() {
    let config = AgentServerLauncherConfig::try_from_values("127.0.0.1", "2024", "agent", "30000")
        .expect("valid config");

    assert_eq!(
        config.connection().agent_server_url,
        "http://127.0.0.1:2024"
    );
    assert_eq!(config.connection().assistant_id, "agent");
    assert_eq!(config.readiness_timeout_ms(), 30_000);

    let localhost =
        AgentServerLauncherConfig::try_from_values("localhost", "65535", "agent_2-beta", "1000")
            .expect("localhost config");
    assert_eq!(
        localhost.connection().agent_server_url,
        "http://localhost:65535"
    );
    assert_eq!(localhost.readiness_timeout_ms(), 1_000);
}

#[test]
fn rejects_remote_hosts_and_invalid_ports() {
    for host in ["0.0.0.0", "::1", "example.com", "127.0.0.1.example.com"] {
        assert_invalid(AgentServerLauncherConfig::try_from_values(
            host, "2024", "agent", "30000",
        ));
    }

    for port in ["", "0", "65536", "-1", "not-a-port"] {
        assert_invalid(AgentServerLauncherConfig::try_from_values(
            "127.0.0.1",
            port,
            "agent",
            "30000",
        ));
    }
}

#[test]
fn rejects_invalid_assistant_ids() {
    for assistant_id in [
        "",
        "../agent",
        "agent name",
        "agent.dot",
        "agent/child",
        &"a".repeat(129),
    ] {
        assert_invalid(AgentServerLauncherConfig::try_from_values(
            "127.0.0.1",
            "2024",
            assistant_id,
            "30000",
        ));
    }

    AgentServerLauncherConfig::try_from_values("127.0.0.1", "2024", &"a".repeat(128), "120000")
        .expect("maximum assistant id and timeout are valid");
}

#[test]
fn rejects_invalid_readiness_timeouts() {
    for timeout in ["", "0", "999", "120001", "-1", "not-a-timeout"] {
        assert_invalid(AgentServerLauncherConfig::try_from_values(
            "127.0.0.1",
            "2024",
            "agent",
            timeout,
        ));
    }
}

#[test]
fn public_errors_and_snapshots_do_not_serialize_launcher_internals() {
    let error = AgentServerPublicError {
        category: AgentServerErrorCategory::ShutdownFailed,
        message: "The local Agent Server could not be stopped safely.".to_string(),
        retryable: true,
    };
    let snapshot = AgentServerLifecycleSnapshot::Failed { error };

    let json = serde_json::to_string(&snapshot).expect("serialize safe public snapshot");

    assert_eq!(
        json,
        r#"{"phase":"failed","error":{"category":"shutdownFailed","message":"The local Agent Server could not be stopped safely.","retryable":true}}"#
    );
    for private_name in [
        "uv",
        "program",
        "args",
        "cwd",
        "workingDirectory",
        "environment",
        "controlToken",
        "readinessTimeoutMs",
    ] {
        assert!(!json.contains(private_name));
    }
}

#[test]
fn ready_snapshot_serializes_only_the_safe_connection() {
    let config = AgentServerLauncherConfig::try_from_values("127.0.0.1", "2024", "agent", "30000")
        .expect("valid config");
    let snapshot = AgentServerLifecycleSnapshot::Ready {
        connection: config.connection(),
    };

    let json = serde_json::to_string(&snapshot).expect("serialize ready snapshot");

    assert_eq!(
        json,
        r#"{"phase":"ready","connection":{"agentServerUrl":"http://127.0.0.1:2024","assistantId":"agent"}}"#
    );
}
