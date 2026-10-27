use std::{future::Future, pin::Pin};

pub(crate) type AgentServerFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;

pub mod client;
pub mod commands;
pub mod http_transport;
mod launcher;
mod lifecycle;
mod readiness;
mod types;

pub use types::{
    AgentRuntimeAccessToken, AgentServerConnection, AgentServerErrorCategory,
    AgentServerLifecycleSnapshot, AgentServerPublicError, AgentUiAccessToken, ApiServerEndpoint,
    AGENT_SERVER_ASSISTANT_ID, AGENT_SERVER_HOST, PREFERRED_AGENT_SERVER_PORT,
};

#[cfg(test)]
pub(crate) use types::AgentControlAccessToken;
pub(crate) use types::{AgentServerApiToken, AgentServerControlConnection};

pub use launcher::{
    development_agent_server_command, sanitize_agent_server_log_line, AgentServerCommand,
};
pub use lifecycle::AgentServerLifecycleState;
pub use readiness::{probe_langgraph_server, ReadinessObservation};
