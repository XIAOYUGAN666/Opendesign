use std::time::Duration;

use reqwest::{redirect::Policy, Client, StatusCode};

use super::{
    types::AgentRuntimeAccessToken, AgentServerConnection, AgentServerFuture, AGENT_SERVER_HOST,
};

const CONNECT_TIMEOUT: Duration = Duration::from_secs(2);
const REQUEST_TIMEOUT: Duration = Duration::from_secs(5);
const MAX_REQUEST_BYTES: usize = 64;
const MAX_RESPONSE_BYTES: u64 = 64 * 1024;
const RECONCILE_PATH: &str = "/workspace-runtime/reconcile";

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum AgentRuntimeReconcileError {
    InvalidEndpoint,
    Unavailable,
    RequestTimeout,
    AuthorizationDenied,
    ContractViolation,
}

pub struct AgentRuntimeReconcileClient {
    client: Client,
}

pub(crate) trait AgentRuntimeReconcilePort: Send + Sync {
    fn reconcile(
        &self,
        connection: &AgentServerConnection,
        runtime_token: AgentRuntimeAccessToken,
    ) -> AgentServerFuture<'_, Result<(), AgentRuntimeReconcileError>>;
}

impl AgentRuntimeReconcileClient {
    pub fn new() -> Result<Self, AgentRuntimeReconcileError> {
        Client::builder()
            // Agent control traffic is authenticated loopback traffic. It must
            // never be sent through the operator's external HTTP proxy.
            .no_proxy()
            .redirect(Policy::none())
            .connect_timeout(CONNECT_TIMEOUT)
            .timeout(REQUEST_TIMEOUT)
            .build()
            .map(|client| Self { client })
            .map_err(|_| AgentRuntimeReconcileError::Unavailable)
    }

    pub async fn reconcile(
        &self,
        connection: &AgentServerConnection,
        runtime_token: AgentRuntimeAccessToken,
    ) -> Result<(), AgentRuntimeReconcileError> {
        let endpoint = reconcile_endpoint(connection)?;
        let body = br#"{"schemaVersion":1}"#;
        debug_assert!(body.len() <= MAX_REQUEST_BYTES);
        let response = self
            .client
            .post(endpoint)
            .bearer_auth(runtime_token.secret())
            .header("content-type", "application/json")
            .body(body.to_vec())
            .send()
            .await
            .map_err(|error| {
                if error.is_timeout() {
                    AgentRuntimeReconcileError::RequestTimeout
                } else {
                    AgentRuntimeReconcileError::Unavailable
                }
            })?;
        if response.status() != StatusCode::NO_CONTENT {
            eprintln!(
                "[agent-server][startup] reconcile endpoint returned HTTP {}",
                response.status().as_u16()
            );
            return Err(match response.status() {
                StatusCode::UNAUTHORIZED | StatusCode::FORBIDDEN => {
                    AgentRuntimeReconcileError::AuthorizationDenied
                }
                StatusCode::INTERNAL_SERVER_ERROR
                | StatusCode::BAD_GATEWAY
                | StatusCode::SERVICE_UNAVAILABLE
                | StatusCode::GATEWAY_TIMEOUT => AgentRuntimeReconcileError::Unavailable,
                _ => AgentRuntimeReconcileError::ContractViolation,
            });
        }
        if response
            .content_length()
            .is_some_and(|length| length > MAX_RESPONSE_BYTES)
        {
            return Err(AgentRuntimeReconcileError::ContractViolation);
        }
        let body = response
            .bytes()
            .await
            .map_err(|_| AgentRuntimeReconcileError::ContractViolation)?;
        if !body.is_empty() || body.len() as u64 > MAX_RESPONSE_BYTES {
            return Err(AgentRuntimeReconcileError::ContractViolation);
        }
        Ok(())
    }
}

impl AgentRuntimeReconcilePort for AgentRuntimeReconcileClient {
    fn reconcile(
        &self,
        connection: &AgentServerConnection,
        runtime_token: AgentRuntimeAccessToken,
    ) -> AgentServerFuture<'_, Result<(), AgentRuntimeReconcileError>> {
        let connection = connection.clone();
        Box::pin(async move { self.reconcile(&connection, runtime_token).await })
    }
}

pub(crate) struct UnavailableAgentRuntimeReconcilePort {
    error: AgentRuntimeReconcileError,
}

impl UnavailableAgentRuntimeReconcilePort {
    pub(crate) fn new(error: AgentRuntimeReconcileError) -> Self {
        Self { error }
    }
}

impl AgentRuntimeReconcilePort for UnavailableAgentRuntimeReconcilePort {
    fn reconcile(
        &self,
        _connection: &AgentServerConnection,
        _runtime_token: AgentRuntimeAccessToken,
    ) -> AgentServerFuture<'_, Result<(), AgentRuntimeReconcileError>> {
        Box::pin(async move { Err(self.error) })
    }
}

fn reconcile_endpoint(
    connection: &AgentServerConnection,
) -> Result<String, AgentRuntimeReconcileError> {
    let port = connection
        .agent_server_url
        .strip_prefix(&format!("http://{AGENT_SERVER_HOST}:"))
        .and_then(|suffix| suffix.parse::<u16>().ok())
        .filter(|port| *port != 0)
        .ok_or(AgentRuntimeReconcileError::InvalidEndpoint)?;
    let canonical = format!("http://{AGENT_SERVER_HOST}:{port}");
    if connection.agent_server_url != canonical {
        return Err(AgentRuntimeReconcileError::InvalidEndpoint);
    }
    Ok(format!("{canonical}{RECONCILE_PATH}"))
}

#[cfg(test)]
mod tests {
    use std::{
        io::{Read, Write},
        net::TcpListener,
        thread,
    };

    use super::{reconcile_endpoint, AgentRuntimeReconcileClient, AgentRuntimeReconcileError};
    use crate::backend::agent::types::AgentRuntimeAccessToken;
    use crate::backend::agent::AgentServerConnection;

    #[test]
    fn reconcile_uses_only_the_canonical_agent_loopback_route() {
        let connection = AgentServerConnection::loopback(8123);
        assert_eq!(
            reconcile_endpoint(&connection),
            Ok("http://127.0.0.1:8123/workspace-runtime/reconcile".to_string())
        );

        let malformed = AgentServerConnection {
            agent_server_url: "http://localhost:8123".to_string(),
            ..connection
        };
        assert_eq!(
            reconcile_endpoint(&malformed),
            Err(AgentRuntimeReconcileError::InvalidEndpoint)
        );
    }

    #[tokio::test]
    async fn reconcile_posts_only_the_fixed_route_with_the_runtime_bearer_token() {
        let listener = TcpListener::bind("127.0.0.1:0").expect("bind loopback listener");
        let port = listener.local_addr().expect("listener address").port();
        let runtime_token = AgentRuntimeAccessToken::from_secret("runtime-test-token");
        let expected_authorization = format!("authorization: Bearer {}", runtime_token.secret());
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().expect("accept reconcile request");
            let mut request = [0_u8; 4096];
            let read = stream.read(&mut request).expect("read reconcile request");
            let request = String::from_utf8_lossy(&request[..read]).to_ascii_lowercase();
            assert!(request.starts_with("post /workspace-runtime/reconcile http/1.1"));
            assert!(request.contains(&expected_authorization.to_ascii_lowercase()));
            assert!(request.contains("content-type: application/json"));
            stream
                .write_all(b"HTTP/1.1 204 No Content\r\nContent-Length: 0\r\n\r\n")
                .expect("write reconcile response");
        });

        let client = AgentRuntimeReconcileClient::new().expect("create reconcile client");
        let result = client
            .reconcile(&AgentServerConnection::loopback(port), runtime_token)
            .await;

        assert_eq!(result, Ok(()));
        server.join().expect("join reconcile server");
    }
}
