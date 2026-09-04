use std::io;

use serde::Serialize;

pub const AGENT_SERVER_HOST: &str = "127.0.0.1";
pub const AGENT_SERVER_ASSISTANT_ID: &str = "agent";
pub const PREFERRED_AGENT_SERVER_PORT: u16 = 2024;

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct AgentServerConnection {
    pub agent_server_url: String,
    pub assistant_id: String,
}

impl AgentServerConnection {
    pub fn loopback(port: u16) -> Self {
        Self {
            agent_server_url: format!("http://{AGENT_SERVER_HOST}:{port}"),
            assistant_id: AGENT_SERVER_ASSISTANT_ID.to_string(),
        }
    }
}

#[derive(Debug, Clone, Copy, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum AgentServerErrorCategory {
    DevelopmentEnvironmentUnavailable,
    PortAllocationFailed,
    SpawnFailed,
    ReadinessTimeout,
    ServerExited,
}

#[derive(Debug, Clone, Serialize, thiserror::Error, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
#[error("Agent Server lifecycle failed")]
pub struct AgentServerPublicError {
    pub category: AgentServerErrorCategory,
    pub retryable: bool,
}

impl AgentServerPublicError {
    pub fn for_category(category: AgentServerErrorCategory) -> Self {
        Self {
            retryable: !matches!(
                category,
                AgentServerErrorCategory::DevelopmentEnvironmentUnavailable
            ),
            category,
        }
    }
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(tag = "phase", rename_all = "camelCase")]
pub enum AgentServerLifecycleSnapshot {
    Stopped,
    Starting,
    WaitingForReadiness,
    Ready { connection: AgentServerConnection },
    Failed { error: AgentServerPublicError },
}

#[derive(Debug, thiserror::Error)]
pub(crate) enum AgentServerInternalError {
    #[error("development environment unavailable: {0}")]
    DevelopmentEnvironment(&'static str),
    #[error("loopback port allocation failed: {0}")]
    PortAllocation(#[source] io::Error),
    #[error("Agent Server spawn failed: {0}")]
    Spawn(#[source] io::Error),
    #[error("Agent Server process supervision failed: {0}")]
    Process(#[source] io::Error),
    #[error("Agent Server shutdown failed: {0}")]
    Shutdown(#[source] io::Error),
}

impl AgentServerInternalError {
    pub(crate) fn to_public_error(&self) -> AgentServerPublicError {
        let category = match self {
            Self::DevelopmentEnvironment(_) => {
                AgentServerErrorCategory::DevelopmentEnvironmentUnavailable
            }
            Self::PortAllocation(_) => AgentServerErrorCategory::PortAllocationFailed,
            Self::Spawn(_) => AgentServerErrorCategory::SpawnFailed,
            Self::Process(_) | Self::Shutdown(_) => AgentServerErrorCategory::ServerExited,
        };
        AgentServerPublicError::for_category(category)
    }
}
