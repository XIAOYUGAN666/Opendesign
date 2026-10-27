//! Private Agent-only HTTP IO. No business or LangGraph protocol interpretation.
use super::{AgentServerConnection, AgentServerLifecycleSnapshot};
use base64::Engine;
use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use std::{
    collections::{HashMap, VecDeque},
    sync::{Arc, Mutex},
    time::Duration,
};
use tokio::sync::{watch, Mutex as AsyncMutex};

const MAX_READ_BYTES: usize = 64 * 1024;
const MAX_REQUESTS: usize = 128;
const MAX_BODY_BYTES: usize = 64 * 1024 * 1024;

struct RequestResource {
    caller: String,
    generation: u64,
    cancelled: watch::Sender<bool>,
    io: AsyncMutex<RequestIo>,
}

enum RequestIo {
    Created(reqwest::Request),
    Streaming {
        response: reqwest::Response,
        buffered: VecDeque<u8>,
    },
    Finished,
}

#[derive(Default)]
struct Registry {
    connection: Option<AgentServerConnection>,
    generation: u64,
    requests: HashMap<String, Arc<RequestResource>>,
}

pub struct AgentHttpTransport {
    client: Result<reqwest::Client, ()>,
    registry: Mutex<Registry>,
}

impl Default for AgentHttpTransport {
    fn default() -> Self {
        Self {
            client: reqwest::Client::builder()
                .no_proxy()
                .redirect(reqwest::redirect::Policy::none())
                .connect_timeout(Duration::from_secs(2))
                .build()
                .map_err(|_| ()),
            registry: Mutex::new(Registry::default()),
        }
    }
}

impl AgentHttpTransport {
    /// Called synchronously while the lifecycle owner holds its transition lock.
    pub(crate) fn update_connection(&self, snapshot: &AgentServerLifecycleSnapshot) {
        let next = match snapshot {
            AgentServerLifecycleSnapshot::Ready { connection } => Some(connection.clone()),
            _ => None,
        };
        let mut registry = self
            .registry
            .lock()
            .unwrap_or_else(|poison| poison.into_inner());
        if registry.connection == next {
            return;
        }
        registry.generation = registry.generation.wrapping_add(1);
        registry.connection = next;
        for (_, resource) in registry.requests.drain() {
            release(&resource);
        }
    }

    pub(crate) fn create(
        &self,
        caller: &str,
        input: AgentHttpCreateInput,
    ) -> Result<AgentHttpCreated, AgentHttpPublicError> {
        let (connection, generation) = {
            let registry = self
                .registry
                .lock()
                .map_err(|_| public_error(AgentHttpErrorCategory::TransportFailed))?;
            let connection = registry
                .connection
                .clone()
                .ok_or_else(|| public_error(AgentHttpErrorCategory::ConnectionUnavailable))?;
            (connection, registry.generation)
        };
        if connection.agent_server_url != input.expected_origin
            || connection.ui_access_token.secret() != input.expected_ui_access_token
        {
            return Err(public_error(AgentHttpErrorCategory::StaleConnection));
        }
        let url = target_url(&connection.agent_server_url, &input.path_and_query)
            .ok_or_else(|| public_error(AgentHttpErrorCategory::InvalidRequest))?;
        let method = reqwest::Method::from_bytes(input.method.as_bytes())
            .map_err(|_| public_error(AgentHttpErrorCategory::InvalidRequest))?;
        if !matches!(
            method,
            reqwest::Method::GET
                | reqwest::Method::HEAD
                | reqwest::Method::POST
                | reqwest::Method::PUT
                | reqwest::Method::PATCH
                | reqwest::Method::DELETE
                | reqwest::Method::OPTIONS
        ) || input.headers.len() > 128
        {
            return Err(public_error(AgentHttpErrorCategory::InvalidRequest));
        }
        let client = self
            .client
            .as_ref()
            .map_err(|_| public_error(AgentHttpErrorCategory::TransportFailed))?;
        let mut request = client.request(method, url);
        for (name, value) in input.headers {
            let name = reqwest::header::HeaderName::from_bytes(name.as_bytes())
                .map_err(|_| public_error(AgentHttpErrorCategory::InvalidRequest))?;
            match name.as_str() {
                // SDK auth is replaced with the lifecycle-owned UI credential only.
                "authorization" | "proxy-authorization" | "cookie" | "x-api-key" => continue,
                "host" | "connection" | "content-length" | "transfer-encoding" | "upgrade"
                | "trailer" | "te" | "proxy-connection" => {
                    return Err(public_error(AgentHttpErrorCategory::InvalidRequest));
                }
                _ => {}
            }
            let value = reqwest::header::HeaderValue::from_str(&value)
                .map_err(|_| public_error(AgentHttpErrorCategory::InvalidRequest))?;
            request = request.header(name, value);
        }
        request = request.bearer_auth(connection.ui_access_token.secret());
        if let Some(body) = input.body_base64 {
            if body.len() > MAX_BODY_BYTES.div_ceil(3) * 4 {
                return Err(public_error(AgentHttpErrorCategory::InvalidRequest));
            }
            let body = base64::engine::general_purpose::STANDARD
                .decode(body)
                .map_err(|_| public_error(AgentHttpErrorCategory::InvalidRequest))?;
            if body.len() > MAX_BODY_BYTES {
                return Err(public_error(AgentHttpErrorCategory::InvalidRequest));
            }
            request = request.body(body);
        }
        let request = request
            .build()
            .map_err(|_| public_error(AgentHttpErrorCategory::InvalidRequest))?;
        let mut registry = self
            .registry
            .lock()
            .map_err(|_| public_error(AgentHttpErrorCategory::TransportFailed))?;
        if registry.generation != generation || registry.connection.as_ref() != Some(&connection) {
            return Err(public_error(AgentHttpErrorCategory::StaleConnection));
        }
        if registry.requests.len() >= MAX_REQUESTS {
            return Err(public_error(AgentHttpErrorCategory::CapacityExceeded));
        }
        let id = uuid::Uuid::new_v4().to_string();
        let (cancelled, _) = watch::channel(false);
        let resource = Arc::new(RequestResource {
            caller: caller.to_owned(),
            generation,
            cancelled,
            io: AsyncMutex::new(RequestIo::Created(request)),
        });
        registry.requests.insert(id.clone(), resource);
        Ok(AgentHttpCreated { request_id: id })
    }

    fn resource(
        &self,
        caller: &str,
        id: &str,
    ) -> Result<Arc<RequestResource>, AgentHttpPublicError> {
        let registry = self
            .registry
            .lock()
            .map_err(|_| public_error(AgentHttpErrorCategory::TransportFailed))?;
        let resource = registry
            .requests
            .get(id)
            .ok_or_else(|| public_error(AgentHttpErrorCategory::RequestNotFound))?;
        if resource.caller != caller {
            return Err(public_error(AgentHttpErrorCategory::CallerMismatch));
        }
        if registry.connection.is_none() || resource.generation != registry.generation {
            return Err(public_error(AgentHttpErrorCategory::StaleConnection));
        }
        Ok(resource.clone())
    }

    pub(crate) async fn send(
        &self,
        caller: &str,
        id: &str,
    ) -> Result<AgentHttpResponseHead, AgentHttpPublicError> {
        let resource = self.resource(caller, id)?;
        let mut cancelled = resource.cancelled.subscribe();
        let mut io = tokio::select! {
            biased;
            _ = cancellation(&mut cancelled) => return Err(public_error(AgentHttpErrorCategory::Cancelled)),
            io = resource.io.lock() => io,
        };
        let request = match std::mem::replace(&mut *io, RequestIo::Finished) {
            RequestIo::Created(request) => request,
            other => {
                *io = other;
                return Err(public_error(AgentHttpErrorCategory::InvalidState));
            }
        };
        let client = self
            .client
            .as_ref()
            .map_err(|_| public_error(AgentHttpErrorCategory::TransportFailed))?;
        let response = tokio::select! {
            biased;
            _ = cancellation(&mut cancelled) => return Err(public_error(AgentHttpErrorCategory::Cancelled)),
            response = client.execute(request) => response,
        };
        let response = match response {
            Ok(response) => response,
            Err(_) => {
                self.cancel(caller, id)?;
                return Err(public_error(AgentHttpErrorCategory::TransportFailed));
            }
        };
        self.resource(caller, id)?;
        let status = response.status();
        let head = AgentHttpResponseHead {
            status: status.as_u16(),
            status_text: status.canonical_reason().unwrap_or("").to_owned(),
            headers: response
                .headers()
                .iter()
                .map(|(name, value)| {
                    (
                        name.to_string(),
                        String::from_utf8_lossy(value.as_bytes()).into_owned(),
                    )
                })
                .collect(),
            url: response.url().to_string(),
        };
        *io = RequestIo::Streaming {
            response,
            buffered: VecDeque::new(),
        };
        Ok(head)
    }

    pub(crate) async fn read(
        &self,
        caller: &str,
        id: &str,
    ) -> Result<Vec<u8>, AgentHttpPublicError> {
        let resource = self.resource(caller, id)?;
        let mut cancelled = resource.cancelled.subscribe();
        let mut io = tokio::select! {
            biased;
            _ = cancellation(&mut cancelled) => return Err(public_error(AgentHttpErrorCategory::Cancelled)),
            io = resource.io.lock() => io,
        };
        let result = tokio::select! {
            biased;
            _ = cancellation(&mut cancelled) => Err(public_error(AgentHttpErrorCategory::Cancelled)),
            result = read_chunk(&mut io) => result,
        };
        match result {
            Ok(bytes) => {
                self.resource(caller, id)?;
                if bytes.is_empty() {
                    *io = RequestIo::Finished;
                }
                Ok(bytes)
            }
            Err(error) => {
                *io = RequestIo::Finished;
                self.cancel(caller, id)?;
                Err(error)
            }
        }
    }

    pub(crate) fn cancel(&self, caller: &str, id: &str) -> Result<(), AgentHttpPublicError> {
        let mut registry = self
            .registry
            .lock()
            .map_err(|_| public_error(AgentHttpErrorCategory::TransportFailed))?;
        if let Some(resource) = registry.requests.get(id) {
            if resource.caller != caller {
                return Err(public_error(AgentHttpErrorCategory::CallerMismatch));
            }
        }
        if let Some(resource) = registry.requests.remove(id) {
            release(&resource);
        }
        Ok(())
    }

    pub(crate) fn cancel_window(&self, caller: &str) {
        let mut registry = self
            .registry
            .lock()
            .unwrap_or_else(|poison| poison.into_inner());
        registry.requests.retain(|_, resource| {
            if resource.caller == caller {
                release(resource);
                false
            } else {
                true
            }
        });
    }
}

fn release(resource: &RequestResource) {
    resource.cancelled.send_replace(true);
    if let Ok(mut io) = resource.io.try_lock() {
        *io = RequestIo::Finished;
    }
}

async fn cancellation(receiver: &mut watch::Receiver<bool>) {
    loop {
        if *receiver.borrow_and_update() {
            return;
        }
        if receiver.changed().await.is_err() {
            return;
        }
    }
}

async fn read_chunk(io: &mut RequestIo) -> Result<Vec<u8>, AgentHttpPublicError> {
    let RequestIo::Streaming { response, buffered } = io else {
        return if matches!(io, RequestIo::Finished) {
            Ok(Vec::new())
        } else {
            Err(public_error(AgentHttpErrorCategory::InvalidState))
        };
    };
    while buffered.is_empty() {
        match response
            .chunk()
            .await
            .map_err(|_| public_error(AgentHttpErrorCategory::TransportFailed))?
        {
            Some(chunk) => buffered.extend(chunk),
            None => return Ok(Vec::new()),
        }
    }
    Ok(buffered
        .drain(..buffered.len().min(MAX_READ_BYTES))
        .collect())
}

fn public_error(category: AgentHttpErrorCategory) -> AgentHttpPublicError {
    AgentHttpPublicError {
        category,
        retryable: matches!(
            category,
            AgentHttpErrorCategory::ConnectionUnavailable | AgentHttpErrorCategory::TransportFailed
        ),
    }
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AgentHttpCreateInput {
    pub expected_origin: String,
    pub expected_ui_access_token: String,
    pub method: String,
    pub path_and_query: String,
    pub headers: Vec<(String, String)>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub body_base64: Option<String>,
}

impl std::fmt::Debug for AgentHttpCreateInput {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("AgentHttpCreateInput([REDACTED])")
    }
}

#[derive(Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AgentHttpRequestInput {
    pub request_id: String,
}

#[derive(Debug, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AgentHttpCreated {
    pub request_id: String,
}

#[derive(Debug, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AgentHttpResponseHead {
    pub status: u16,
    pub status_text: String,
    pub headers: Vec<(String, String)>,
    pub url: String,
}

#[derive(Debug, Clone, Copy, Serialize, JsonSchema, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum AgentHttpErrorCategory {
    InvalidRequest,
    ConnectionUnavailable,
    StaleConnection,
    RequestNotFound,
    CallerMismatch,
    InvalidState,
    Cancelled,
    TransportFailed,
    CapacityExceeded,
}

#[derive(Debug, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AgentHttpPublicError {
    pub category: AgentHttpErrorCategory,
    pub retryable: bool,
}

#[derive(JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AgentHttpContract {
    pub create_input: AgentHttpCreateInput,
    pub request_input: AgentHttpRequestInput,
    pub created: AgentHttpCreated,
    pub response_head: AgentHttpResponseHead,
    pub error: AgentHttpPublicError,
}

#[tauri::command]
pub async fn create_agent_http_request(
    window: tauri::WebviewWindow,
    state: tauri::State<'_, super::AgentServerLifecycleState>,
    input: AgentHttpCreateInput,
) -> Result<AgentHttpCreated, AgentHttpPublicError> {
    state.http_transport().create(window.label(), input)
}

#[tauri::command]
pub async fn send_agent_http_request(
    window: tauri::WebviewWindow,
    state: tauri::State<'_, super::AgentServerLifecycleState>,
    input: AgentHttpRequestInput,
) -> Result<AgentHttpResponseHead, AgentHttpPublicError> {
    state
        .http_transport()
        .send(window.label(), &input.request_id)
        .await
}

#[tauri::command]
pub async fn read_agent_http_body(
    window: tauri::WebviewWindow,
    state: tauri::State<'_, super::AgentServerLifecycleState>,
    input: AgentHttpRequestInput,
) -> Result<tauri::ipc::Response, AgentHttpPublicError> {
    state
        .http_transport()
        .read(window.label(), &input.request_id)
        .await
        .map(tauri::ipc::Response::new)
}

#[tauri::command]
pub async fn cancel_agent_http_request(
    window: tauri::WebviewWindow,
    state: tauri::State<'_, super::AgentServerLifecycleState>,
    input: AgentHttpRequestInput,
) -> Result<(), AgentHttpPublicError> {
    state
        .http_transport()
        .cancel(window.label(), &input.request_id)
}

#[cfg(test)]
mod tests;

fn target_url(origin: &str, path: &str) -> Option<reqwest::Url> {
    let port = origin
        .strip_prefix("http://127.0.0.1:")?
        .parse::<u16>()
        .ok()?;
    if port == 0
        || origin != format!("http://127.0.0.1:{port}")
        || !path.starts_with('/')
        || path.starts_with("//")
        || path.contains(['\\', '#'])
        || path.chars().any(char::is_control)
    {
        return None;
    }
    let url = reqwest::Url::parse(&format!("{origin}{path}")).ok()?;
    let actual = match url.query() {
        Some(query) => format!("{}?{query}", url.path()),
        None => url.path().to_owned(),
    };
    (url.origin().ascii_serialization() == origin && actual == path).then_some(url)
}

#[cfg(test)]
fn validate_target(origin: &str, path: &str) -> bool {
    target_url(origin, path).is_some()
}
