use tauri::Manager;

use super::{
    agent::{
        AgentServerApiToken, AgentServerConnection, AgentServerErrorCategory,
        AgentServerLifecycleSnapshot, AgentServerLifecycleState, AgentServerPublicError,
        ApiServerEndpoint,
    },
    api::{ApiServerConnection, ApiServerLifecycleSnapshot, ApiServerLifecycleState},
};

pub(crate) fn start(app: &tauri::AppHandle) {
    let app = app.clone();
    tauri::async_runtime::spawn(async move {
        let api = app.state::<ApiServerLifecycleState>();
        let result = api.start_on_app_setup(&app).await;
        if let Err(error) = &result {
            eprintln!("[api-server][startup] {:?}", error.category);
        }

        let (endpoint, token) = agent_api_context(&api, result.as_ref().ok());
        let agent = app.state::<AgentServerLifecycleState>();
        if let Err(error) = agent.start_on_app_setup(&app, endpoint, token).await {
            eprintln!("[agent-server][startup] {:?}", error.category);
        }
    });
}

pub(crate) fn shutdown(app: &tauri::AppHandle) {
    let agent = app.state::<AgentServerLifecycleState>();
    if let Err(error) = tauri::async_runtime::block_on(agent.shutdown_for_exit()) {
        eprintln!("[agent-server][shutdown] {error}");
    }
    #[cfg(windows)]
    tauri::async_runtime::block_on(app.state::<crate::execution::ExecutionRunner>().shutdown());
    let api = app.state::<ApiServerLifecycleState>();
    tauri::async_runtime::block_on(api.shutdown_for_exit());
}

pub(super) async fn retry_agent(
    app: &tauri::AppHandle,
    agent: &AgentServerLifecycleState,
    api: &ApiServerLifecycleState,
) -> Result<AgentServerConnection, AgentServerPublicError> {
    let api_connection = match api.snapshot().await {
        ApiServerLifecycleSnapshot::Ready { connection } => Some(connection),
        _ if should_retry_dependency(&agent.snapshot().await, false) => Some(
            api.retry(app.clone())
                .await
                .map_err(|error| AgentServerPublicError {
                    category: AgentServerErrorCategory::RuntimeReconciliationFailed,
                    retryable: error.retryable,
                })?,
        ),
        _ => None,
    };

    let (endpoint, token) = agent_api_context(api, api_connection.as_ref());
    agent.retry(Some(app), endpoint, token).await
}

fn should_retry_dependency(agent: &AgentServerLifecycleSnapshot, api_ready: bool) -> bool {
    !api_ready
        && matches!(
            agent,
            AgentServerLifecycleSnapshot::Failed { error }
                if error.category == AgentServerErrorCategory::RuntimeReconciliationFailed
        )
}

fn agent_api_context(
    api: &ApiServerLifecycleState,
    connection: Option<&ApiServerConnection>,
) -> (Option<ApiServerEndpoint>, Option<AgentServerApiToken>) {
    let endpoint =
        connection.and_then(|connection| ApiServerEndpoint::parse(connection.endpoint()).ok());
    let token = endpoint
        .as_ref()
        .and_then(|_| api.agent_access_token().ok().map(Into::into));
    (endpoint, token)
}

#[cfg(test)]
mod tests {
    use super::super::agent::{
        AgentServerErrorCategory, AgentServerLifecycleSnapshot, AgentServerPublicError,
    };
    use super::should_retry_dependency;

    #[test]
    fn retry_recovers_only_an_unavailable_dependency_after_reconciliation_failure() {
        for (category, expected) in [
            (AgentServerErrorCategory::RuntimeReconciliationFailed, true),
            (AgentServerErrorCategory::ServerExited, false),
        ] {
            let agent = AgentServerLifecycleSnapshot::Failed {
                error: AgentServerPublicError::for_category(category),
            };
            assert_eq!(should_retry_dependency(&agent, false), expected);
            assert!(!should_retry_dependency(&agent, true));
        }
    }
}
