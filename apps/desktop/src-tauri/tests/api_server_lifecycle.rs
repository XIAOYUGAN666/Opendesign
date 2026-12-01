use desktop_core::backend::api::{ApiServerLifecycleSnapshot, ApiServerLifecycleState};

#[tokio::test]
async fn a_new_api_server_lifecycle_is_stopped_without_spawning_a_process() {
    let lifecycle = ApiServerLifecycleState::new();
    assert_eq!(
        lifecycle.snapshot().await,
        ApiServerLifecycleSnapshot::Stopped
    );
}
