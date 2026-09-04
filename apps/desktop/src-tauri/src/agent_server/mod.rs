use std::{future::Future, pin::Pin};

pub(crate) type AgentServerFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;

pub mod commands;
mod launcher;
mod lifecycle;
mod port;
mod process_tree;
mod readiness;
mod types;

pub use types::{
    AgentServerConnection, AgentServerErrorCategory, AgentServerLifecycleSnapshot,
    AgentServerPublicError, AGENT_SERVER_ASSISTANT_ID, AGENT_SERVER_HOST,
    PREFERRED_AGENT_SERVER_PORT,
};

pub use launcher::{
    development_agent_server_command, sanitize_agent_server_log_line, AgentServerCommand,
};
pub use lifecycle::AgentServerLifecycleState;
pub use readiness::{probe_langgraph_server, ReadinessObservation};
