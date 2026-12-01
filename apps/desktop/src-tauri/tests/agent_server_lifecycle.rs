use desktop_core::backend::agent::{AgentServerLifecycleSnapshot, AgentServerLifecycleState};

#[tokio::test]
async fn a_new_lifecycle_is_stopped_and_does_not_spawn_during_construction() {
    let lifecycle = AgentServerLifecycleState::new();
    assert_eq!(
        lifecycle.snapshot().await,
        AgentServerLifecycleSnapshot::Stopped
    );
}
