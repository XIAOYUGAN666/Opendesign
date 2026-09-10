use std::{fmt, io, net::SocketAddr, path::PathBuf};

use serde::Serialize;

pub const API_SERVER_HOST: &str = "127.0.0.1";

#[derive(Clone, PartialEq, Eq, Serialize)]
#[serde(transparent)]
pub struct PublicApiAccessToken(String);

impl fmt::Debug for PublicApiAccessToken {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("PublicApiAccessToken([REDACTED])")
    }
}

#[derive(Clone, PartialEq, Eq)]
pub(crate) struct TauriInternalApiToken(String);

impl fmt::Debug for TauriInternalApiToken {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("TauriInternalApiToken([REDACTED])")
    }
}

#[derive(Clone, PartialEq, Eq)]
pub(crate) struct AgentInternalApiToken(String);

impl fmt::Debug for AgentInternalApiToken {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("AgentInternalApiToken([REDACTED])")
    }
}

#[derive(Clone, Debug)]
pub(crate) struct ApiServerLaunchConfig {
    pub data_dir: PathBuf,
    pub public_token: PublicApiAccessToken,
    pub tauri_token: TauriInternalApiToken,
    pub agent_token: AgentInternalApiToken,
}

#[derive(Clone, Debug)]
pub(crate) struct ApiServerCredentials {
    public_token: PublicApiAccessToken,
    tauri_token: TauriInternalApiToken,
    agent_token: AgentInternalApiToken,
}

impl ApiServerCredentials {
    pub(crate) fn generate() -> Result<Self, ApiServerInternalError> {
        let mut public = [0_u8; 32];
        let mut tauri = [0_u8; 32];
        let mut agent = [0_u8; 32];
        getrandom::fill(&mut public)
            .map_err(|error| ApiServerInternalError::TokenGeneration(error.to_string()))?;
        getrandom::fill(&mut tauri)
            .map_err(|error| ApiServerInternalError::TokenGeneration(error.to_string()))?;
        getrandom::fill(&mut agent)
            .map_err(|error| ApiServerInternalError::TokenGeneration(error.to_string()))?;
        Ok(Self {
            public_token: PublicApiAccessToken(encode_lower_hex(&public)),
            tauri_token: TauriInternalApiToken(encode_lower_hex(&tauri)),
            agent_token: AgentInternalApiToken(encode_lower_hex(&agent)),
        })
    }

    pub(crate) fn launch_config(&self, data_dir: PathBuf) -> ApiServerLaunchConfig {
        ApiServerLaunchConfig {
            data_dir,
            public_token: self.public_token.clone(),
            tauri_token: self.tauri_token.clone(),
            agent_token: self.agent_token.clone(),
        }
    }

    pub(crate) fn internal_token(&self) -> TauriInternalApiToken {
        self.tauri_token.clone()
    }

    pub(crate) fn agent_token(&self) -> AgentInternalApiToken {
        self.agent_token.clone()
    }
}

fn encode_lower_hex(bytes: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut encoded = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        encoded.push(HEX[(byte >> 4) as usize] as char);
        encoded.push(HEX[(byte & 0x0f) as usize] as char);
    }
    encoded
}

impl TauriInternalApiToken {
    pub(crate) fn secret(&self) -> &str {
        &self.0
    }
}

impl AgentInternalApiToken {
    pub(crate) fn secret(&self) -> &str {
        &self.0
    }
}

impl PublicApiAccessToken {
    pub(crate) fn secret(&self) -> &str {
        &self.0
    }
}

#[cfg(test)]
mod tests {
    use super::{ApiServerConnection, ApiServerCredentials, ApiServerLaunchConfig};

    #[test]
    fn credentials_generate_three_distinct_256_bit_values() {
        let credentials = ApiServerCredentials::generate().expect("generate credentials");
        let values = [
            credentials.public_token.secret(),
            credentials.tauri_token.secret(),
            credentials.agent_token.secret(),
        ];
        assert!(values.iter().all(|value| value.len() == 64));
        assert!(values[0] != values[1] && values[0] != values[2] && values[1] != values[2]);

        let debug = format!("{credentials:?}");
        for value in values {
            assert!(!debug.contains(value));
        }
        assert!(debug.contains("[REDACTED]"));
    }

    #[test]
    fn api_connection_serializes_only_the_public_token() {
        let credentials = ApiServerCredentials::generate().expect("generate credentials");
        let config: ApiServerLaunchConfig =
            credentials.launch_config(std::path::PathBuf::from("data"));
        let connection = ApiServerConnection::loopback(
            "127.0.0.1:8124".parse().expect("loopback address"),
            config.public_token,
        );
        let serialized = serde_json::to_string(&connection).expect("serialize connection");
        assert!(serialized.contains(connection.public_access_token.secret()));
        assert!(!serialized.contains(config.tauri_token.secret()));
        assert!(!serialized.contains(config.agent_token.secret()));
        assert!(!serialized.contains("tauriToken"));
        assert!(!serialized.contains("agentToken"));
    }
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct ApiServerConnection {
    pub api_server_url: String,
    pub public_access_token: PublicApiAccessToken,
}

impl ApiServerConnection {
    pub(crate) fn loopback(address: SocketAddr, public_access_token: PublicApiAccessToken) -> Self {
        Self {
            api_server_url: format!("http://{API_SERVER_HOST}:{}", address.port()),
            public_access_token,
        }
    }

    pub fn endpoint(&self) -> &str {
        &self.api_server_url
    }
}

#[derive(Debug, Clone, Copy, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum ApiServerErrorCategory {
    DevelopmentEnvironmentUnavailable,
    PortAllocationFailed,
    SpawnFailed,
    ReadinessTimeout,
    ServerExited,
}

#[derive(Debug, Clone, Serialize, thiserror::Error, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
#[error("API Server lifecycle failed")]
pub struct ApiServerPublicError {
    pub category: ApiServerErrorCategory,
    pub retryable: bool,
}

impl ApiServerPublicError {
    pub fn for_category(category: ApiServerErrorCategory) -> Self {
        Self {
            retryable: !matches!(
                category,
                ApiServerErrorCategory::DevelopmentEnvironmentUnavailable
            ),
            category,
        }
    }
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(tag = "phase", rename_all = "camelCase")]
pub enum ApiServerLifecycleSnapshot {
    Stopped,
    Starting,
    WaitingForReadiness,
    Ready { connection: ApiServerConnection },
    Failed { error: ApiServerPublicError },
}

#[derive(Debug, thiserror::Error)]
pub(crate) enum ApiServerInternalError {
    #[error("development environment unavailable: {0}")]
    DevelopmentEnvironment(&'static str),
    #[error("API Server data directory unavailable: {0}")]
    DataDirectory(#[source] io::Error),
    #[error("loopback port allocation failed: {0}")]
    PortAllocation(#[source] io::Error),
    #[error("API Server token generation failed: {0}")]
    TokenGeneration(String),
    #[error("API Server spawn failed: {0}")]
    Spawn(#[source] io::Error),
    #[error("API Server process supervision failed: {0}")]
    Process(#[source] io::Error),
    #[error("API Server shutdown failed: {0}")]
    Shutdown(#[source] io::Error),
}

impl ApiServerInternalError {
    pub(crate) fn to_public_error(&self) -> ApiServerPublicError {
        let category = match self {
            Self::DevelopmentEnvironment(_) | Self::DataDirectory(_) | Self::TokenGeneration(_) => {
                ApiServerErrorCategory::DevelopmentEnvironmentUnavailable
            }
            Self::PortAllocation(_) => ApiServerErrorCategory::PortAllocationFailed,
            Self::Spawn(_) => ApiServerErrorCategory::SpawnFailed,
            Self::Process(_) | Self::Shutdown(_) => ApiServerErrorCategory::ServerExited,
        };
        ApiServerPublicError::for_category(category)
    }
}
