use desktop_core::backend::agent::{
    AgentServerConnection, AgentServerErrorCategory, AgentServerLifecycleSnapshot,
    AgentServerPublicError,
};
use serde_json::json;

#[test]
fn lifecycle_values_use_the_exact_safe_camel_case_contract() {
    let ready = AgentServerLifecycleSnapshot::Ready {
        connection: AgentServerConnection::loopback(8123),
    };
    assert_eq!(
        serde_json::to_value(ready).expect("serialize ready"),
        json!({
            "phase": "ready",
            "connection": {
                "agentServerUrl": "http://127.0.0.1:8123",
                "assistantId": "agent",
                "uiAccessToken": "test-ui-access-token"
            }
        })
    );

    assert_eq!(
        serde_json::to_value(AgentServerLifecycleSnapshot::WaitingForReadiness)
            .expect("serialize waiting"),
        json!({ "phase": "waitingForReadiness" })
    );
}

#[test]
fn public_errors_have_only_category_and_retryable() {
    let cases = [
        (
            AgentServerErrorCategory::DevelopmentEnvironmentUnavailable,
            false,
        ),
        (AgentServerErrorCategory::PortAllocationFailed, true),
        (AgentServerErrorCategory::SpawnFailed, true),
        (AgentServerErrorCategory::ReadinessTimeout, true),
        (AgentServerErrorCategory::ServerExited, true),
    ];
    for (category, retryable) in cases {
        let value = serde_json::to_value(AgentServerPublicError::for_category(category))
            .expect("serialize public error");
        assert_eq!(value.as_object().expect("error object").len(), 2);
        assert_eq!(value["retryable"], retryable);
        assert!(value.get("message").is_none());
    }
}
