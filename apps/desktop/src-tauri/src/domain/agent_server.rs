use serde::Serialize;

const MIN_READINESS_TIMEOUT_MS: u64 = 1_000;
const MAX_READINESS_TIMEOUT_MS: u64 = 120_000;
const MAX_ASSISTANT_ID_LENGTH: usize = 128;

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct AgentServerConnection {
    pub agent_server_url: String,
    pub assistant_id: String,
}

#[derive(Debug, Clone, Copy, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum AgentServerErrorCategory {
    InvalidLauncherConfig,
    SpawnFailed,
    ReadinessTimeout,
    ServerExited,
    ShutdownFailed,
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

#[derive(Debug, Clone, Serialize, thiserror::Error, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
#[error("{message}")]
pub struct AgentServerPublicError {
    pub category: AgentServerErrorCategory,
    pub message: String,
    pub retryable: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct AgentServerLauncherConfig {
    host: String,
    port: u16,
    assistant_id: String,
    readiness_timeout_ms: u64,
}

impl AgentServerLauncherConfig {
    pub fn try_from_values(
        host: &str,
        port: &str,
        assistant_id: &str,
        readiness_timeout_ms: &str,
    ) -> Result<Self, AgentServerPublicError> {
        if !matches!(host, "127.0.0.1" | "localhost") {
            return Err(invalid_launcher_config());
        }

        let port = port
            .parse::<u16>()
            .ok()
            .filter(|port| *port != 0)
            .ok_or_else(invalid_launcher_config)?;

        if assistant_id.is_empty()
            || assistant_id.len() > MAX_ASSISTANT_ID_LENGTH
            || !assistant_id
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
        {
            return Err(invalid_launcher_config());
        }

        let readiness_timeout_ms = readiness_timeout_ms
            .parse::<u64>()
            .ok()
            .filter(|timeout| {
                (MIN_READINESS_TIMEOUT_MS..=MAX_READINESS_TIMEOUT_MS).contains(timeout)
            })
            .ok_or_else(invalid_launcher_config)?;

        Ok(Self {
            host: host.to_string(),
            port,
            assistant_id: assistant_id.to_string(),
            readiness_timeout_ms,
        })
    }

    pub fn connection(&self) -> AgentServerConnection {
        AgentServerConnection {
            agent_server_url: format!("http://{}:{}", self.host, self.port),
            assistant_id: self.assistant_id.clone(),
        }
    }

    pub fn readiness_timeout_ms(&self) -> u64 {
        self.readiness_timeout_ms
    }
}

pub(crate) fn invalid_launcher_config() -> AgentServerPublicError {
    AgentServerPublicError {
        category: AgentServerErrorCategory::InvalidLauncherConfig,
        message: "The local Agent Server launcher configuration is invalid.".to_string(),
        retryable: false,
    }
}
