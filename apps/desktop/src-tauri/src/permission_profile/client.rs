use std::time::Duration;

use reqwest::{redirect::Policy, Client, StatusCode};
use serde::Deserialize;

use super::{
    ApplicationPermissionProfileSnapshot, PermissionProfile, PermissionProfileErrorCategory,
    PermissionProfilePublicError, ResetApplicationPermissionProfileRequest,
    SetApplicationPermissionProfileRequest, WorkspaceRules, WorkspaceRulesAction,
};
use crate::backend::agent::AgentServerControlConnection;

const CONNECT_TIMEOUT: Duration = Duration::from_secs(2);
const GET_REQUEST_TIMEOUT: Duration = Duration::from_secs(5);
const MUTATION_REQUEST_TIMEOUT: Duration = Duration::from_secs(30);
const MAX_REQUEST_BYTES: usize = 256;
const MAX_RESPONSE_BYTES: u64 = 64 * 1024;
const PROFILE_PATH: &str = "/application/permission-profile";
const RESET_PATH: &str = "/application/permission-profile/reset";

pub(crate) struct PermissionProfileClient {
    get_client: Client,
    mutation_client: Client,
}

impl PermissionProfileClient {
    pub(crate) fn new() -> Result<Self, PermissionProfilePublicError> {
        let build = |timeout| {
            Client::builder()
                // The Agent control endpoint is Tauri-owned loopback traffic.
                .no_proxy()
                .redirect(Policy::none())
                .connect_timeout(CONNECT_TIMEOUT)
                .timeout(timeout)
                .build()
        };
        Ok(Self {
            get_client: build(GET_REQUEST_TIMEOUT)
                .map_err(|_| PermissionProfilePublicError::unavailable(true))?,
            mutation_client: build(MUTATION_REQUEST_TIMEOUT)
                .map_err(|_| PermissionProfilePublicError::unavailable(true))?,
        })
    }

    pub(crate) async fn get(
        &self,
        connection: &AgentServerControlConnection,
    ) -> Result<ApplicationPermissionProfileSnapshot, PermissionProfilePublicError> {
        let endpoint = profile_endpoint(connection, PROFILE_PATH)?;
        let response = self
            .get_client
            .get(endpoint)
            .bearer_auth(connection.control_token().secret())
            .send()
            .await
            .map_err(network_error)?;
        parse_response(response, 1).await
    }

    pub(crate) async fn set(
        &self,
        connection: &AgentServerControlConnection,
        profile: PermissionProfile,
        expected_revision: u64,
    ) -> Result<ApplicationPermissionProfileSnapshot, PermissionProfilePublicError> {
        self.update(connection, PROFILE_PATH, profile, expected_revision)
            .await
    }

    pub(crate) async fn get_thread(
        &self,
        connection: &AgentServerControlConnection,
        thread_id: uuid::Uuid,
    ) -> Result<ApplicationPermissionProfileSnapshot, PermissionProfilePublicError> {
        let endpoint =
            profile_endpoint(connection, &format!("{PROFILE_PATH}/threads/{thread_id}"))?;
        let response = self
            .get_client
            .get(endpoint)
            .bearer_auth(connection.control_token().secret())
            .send()
            .await
            .map_err(network_error)?;
        parse_response(response, 0).await
    }

    pub(crate) async fn set_thread(
        &self,
        connection: &AgentServerControlConnection,
        thread_id: uuid::Uuid,
        profile: PermissionProfile,
        expected_revision: u64,
    ) -> Result<ApplicationPermissionProfileSnapshot, PermissionProfilePublicError> {
        self.update(
            connection,
            &format!("{PROFILE_PATH}/threads/{thread_id}"),
            profile,
            expected_revision,
        )
        .await
    }

    async fn update(
        &self,
        connection: &AgentServerControlConnection,
        path: &str,
        profile: PermissionProfile,
        expected_revision: u64,
    ) -> Result<ApplicationPermissionProfileSnapshot, PermissionProfilePublicError> {
        let endpoint = profile_endpoint(connection, path)?;
        let body = serde_json::to_vec(&SetApplicationPermissionProfileRequest {
            profile,
            expected_revision,
        })
        .map_err(|_| PermissionProfilePublicError::unavailable(false))?;
        debug_assert!(body.len() <= MAX_REQUEST_BYTES);
        let response = self
            .mutation_client
            .put(endpoint)
            .bearer_auth(connection.control_token().secret())
            .header("content-type", "application/json")
            .body(body)
            .send()
            .await
            .map_err(network_error)?;
        parse_response(response, 1).await
    }

    pub(crate) async fn reset(
        &self,
        connection: &AgentServerControlConnection,
        expected_revision: u64,
    ) -> Result<ApplicationPermissionProfileSnapshot, PermissionProfilePublicError> {
        let endpoint = profile_endpoint(connection, RESET_PATH)?;
        let body =
            serde_json::to_vec(&ResetApplicationPermissionProfileRequest { expected_revision })
                .map_err(|_| PermissionProfilePublicError::unavailable(false))?;
        debug_assert!(body.len() <= MAX_REQUEST_BYTES);
        let response = self
            .mutation_client
            .post(endpoint)
            .bearer_auth(connection.control_token().secret())
            .header("content-type", "application/json")
            .body(body)
            .send()
            .await
            .map_err(network_error)?;
        parse_response(response, 1).await
    }

    pub(crate) async fn rules(
        &self,
        connection: &AgentServerControlConnection,
        workspace_id: uuid::Uuid,
        binding_version: u32,
        action: WorkspaceRulesAction,
    ) -> Result<WorkspaceRules, PermissionProfilePublicError> {
        let base = format!("/application/permission-rules/workspaces/{workspace_id}");
        let endpoint = profile_endpoint(connection, &base)?;
        let request = match action {
            WorkspaceRulesAction::List => self.get_client.get(endpoint),
            WorkspaceRulesAction::Save {
                expected_revision,
                rule,
            } => self
                .mutation_client
                .post(endpoint)
                .json(&serde_json::json!({"expectedRevision": expected_revision, "rule": rule})),
            WorkspaceRulesAction::Remove {
                expected_revision,
                rule_id,
            } => self
                .mutation_client
                .delete(format!("{endpoint}/{rule_id}"))
                .query(&[("expectedRevision", expected_revision)]),
        };
        let response = request
            .query(&[("bindingVersion", binding_version)])
            .bearer_auth(connection.control_token().secret())
            .send()
            .await
            .map_err(network_error)?;
        if response.status() != StatusCode::OK {
            return parse_error_response(response).await;
        }
        let body = bounded_body(response).await?;
        let rules: WorkspaceRules = serde_json::from_slice(&body)
            .map_err(|_| PermissionProfilePublicError::unavailable(false))?;
        if rules.workspace_id != workspace_id || rules.binding_version != binding_version {
            return Err(PermissionProfilePublicError::unavailable(false));
        }
        Ok(rules)
    }
}

fn profile_endpoint(
    connection: &AgentServerControlConnection,
    path: &str,
) -> Result<String, PermissionProfilePublicError> {
    let endpoint = connection.agent_server_url();
    let port = endpoint
        .strip_prefix("http://127.0.0.1:")
        .and_then(|suffix| suffix.parse::<u16>().ok())
        .filter(|port| *port != 0)
        .ok_or_else(|| PermissionProfilePublicError::unavailable(false))?;
    let canonical = format!("http://127.0.0.1:{port}");
    if endpoint != canonical {
        return Err(PermissionProfilePublicError::unavailable(false));
    }
    Ok(format!("{canonical}{path}"))
}

fn network_error(error: reqwest::Error) -> PermissionProfilePublicError {
    PermissionProfilePublicError::unavailable(error.is_timeout())
}

async fn parse_response(
    response: reqwest::Response,
    minimum_revision: u64,
) -> Result<ApplicationPermissionProfileSnapshot, PermissionProfilePublicError> {
    if response.status() != StatusCode::OK {
        return parse_error_response(response).await;
    }
    let body = bounded_body(response).await?;
    let snapshot: ApplicationPermissionProfileSnapshot = serde_json::from_slice(&body)
        .map_err(|_| PermissionProfilePublicError::unavailable(false))?;
    snapshot
        .is_valid(minimum_revision)
        .then_some(snapshot)
        .ok_or_else(|| PermissionProfilePublicError::unavailable(false))
}

async fn parse_error_response<T>(
    response: reqwest::Response,
) -> Result<T, PermissionProfilePublicError> {
    let status = response.status();
    let fallback_retryable = matches!(
        status,
        StatusCode::INTERNAL_SERVER_ERROR
            | StatusCode::BAD_GATEWAY
            | StatusCode::SERVICE_UNAVAILABLE
            | StatusCode::GATEWAY_TIMEOUT
    );
    let Ok(body) = bounded_body(response).await else {
        return Err(PermissionProfilePublicError::unavailable(
            fallback_retryable,
        ));
    };
    #[derive(Deserialize)]
    #[serde(deny_unknown_fields)]
    struct ErrorEnvelope {
        error: PermissionProfilePublicError,
    }
    let Ok(envelope) = serde_json::from_slice::<ErrorEnvelope>(&body) else {
        return Err(PermissionProfilePublicError::unavailable(
            fallback_retryable,
        ));
    };
    let allowed_for_status = match status {
        StatusCode::CONFLICT => matches!(
            envelope.error.category,
            PermissionProfileErrorCategory::PermissionProfileConflict
                | PermissionProfileErrorCategory::PermissionProfileUnavailable
        ),
        StatusCode::SERVICE_UNAVAILABLE => matches!(
            envelope.error.category,
            PermissionProfileErrorCategory::PermissionProfileUnavailable
        ),
        _ => false,
    };
    if allowed_for_status {
        Err(envelope.error)
    } else {
        Err(PermissionProfilePublicError::unavailable(
            fallback_retryable,
        ))
    }
}

async fn bounded_body(
    response: reqwest::Response,
) -> Result<Vec<u8>, PermissionProfilePublicError> {
    if response
        .content_length()
        .is_some_and(|length| length > MAX_RESPONSE_BYTES)
    {
        return Err(PermissionProfilePublicError::unavailable(false));
    }
    let body = response
        .bytes()
        .await
        .map_err(|_| PermissionProfilePublicError::unavailable(false))?;
    if body.len() as u64 > MAX_RESPONSE_BYTES {
        return Err(PermissionProfilePublicError::unavailable(false));
    }
    Ok(body.to_vec())
}

#[cfg(test)]
mod tests {
    use std::{
        io::{Read, Write},
        net::TcpListener,
        thread,
    };

    use super::PermissionProfileClient;
    use crate::{
        backend::agent::{AgentControlAccessToken, AgentServerControlConnection},
        permission_profile::PermissionProfile,
    };

    fn control_connection(port: u16) -> AgentServerControlConnection {
        AgentServerControlConnection::from_ready_connection(
            &crate::backend::agent::AgentServerConnection::loopback(port),
            AgentControlAccessToken::from_secret("control-test-token"),
        )
        .expect("canonical connection")
    }

    fn read_request(stream: &mut std::net::TcpStream) -> String {
        let mut request = Vec::new();
        let mut chunk = [0_u8; 1024];
        loop {
            let read = stream.read(&mut chunk).expect("read request");
            request.extend_from_slice(&chunk[..read]);
            if request.windows(4).any(|window| window == b"\r\n\r\n") {
                break;
            }
        }
        let headers = String::from_utf8_lossy(&request).to_string();
        let content_length = headers
            .lines()
            .find_map(|line| line.strip_prefix("content-length: "))
            .and_then(|value| value.trim().parse::<usize>().ok())
            .unwrap_or_default();
        let header_end = request
            .windows(4)
            .position(|window| window == b"\r\n\r\n")
            .expect("header terminator")
            + 4;
        while request.len() < header_end + content_length {
            let read = stream.read(&mut chunk).expect("read request body");
            request.extend_from_slice(&chunk[..read]);
        }
        String::from_utf8(request).expect("UTF-8 request")
    }

    fn write_snapshot_response(stream: &mut std::net::TcpStream, body: &str) {
        write!(
            stream,
            "HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\r\n{}",
            body.len(),
            body,
        )
        .expect("write profile response");
    }

    #[tokio::test]
    async fn profile_client_sends_only_the_fixed_control_routes_and_bearer_token() {
        let listener = TcpListener::bind("127.0.0.1:0").expect("bind loopback listener");
        let port = listener.local_addr().expect("listener address").port();
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().expect("accept GET");
            let get = read_request(&mut stream).to_ascii_lowercase();
            assert!(get.starts_with("get /application/permission-profile http/1.1"));
            assert!(get.contains("authorization: bearer control-test-token"));
            write_snapshot_response(&mut stream, "{\"record\":{\"profile\":\"ask_user\",\"revision\":1,\"schemaVersion\":1,\"updatedAt\":\"2026-09-11T00:00:00Z\"}}");

            let (mut stream, _) = listener.accept().expect("accept PUT");
            let put = read_request(&mut stream).to_ascii_lowercase();
            assert!(put.starts_with("put /application/permission-profile http/1.1"));
            assert!(put.contains("authorization: bearer control-test-token"));
            assert!(put.contains("{\"profile\":\"auto_review\",\"expectedrevision\":1}"));
            write_snapshot_response(&mut stream, "{\"record\":{\"profile\":\"auto_review\",\"revision\":2,\"schemaVersion\":1,\"updatedAt\":\"2026-09-11T00:00:00Z\"}}");

            let (mut stream, _) = listener.accept().expect("accept reset");
            let reset = read_request(&mut stream).to_ascii_lowercase();
            assert!(reset.starts_with("post /application/permission-profile/reset http/1.1"));
            assert!(reset.contains("authorization: bearer control-test-token"));
            assert!(reset.contains("{\"expectedrevision\":2}"));
            write_snapshot_response(&mut stream, "{\"record\":{\"profile\":\"ask_user\",\"revision\":3,\"schemaVersion\":1,\"updatedAt\":\"2026-09-11T00:00:00Z\"}}");
        });

        let client = PermissionProfileClient::new().expect("create client");
        let connection = control_connection(port);
        assert_eq!(
            client.get(&connection).await.expect("GET").record.revision,
            1
        );
        assert_eq!(
            client
                .set(&connection, PermissionProfile::AutoReview, 1)
                .await
                .expect("PUT")
                .record
                .revision,
            2
        );
        assert_eq!(
            client
                .reset(&connection, 2)
                .await
                .expect("reset")
                .record
                .revision,
            3
        );
        server.join().expect("join control server");
    }
}
