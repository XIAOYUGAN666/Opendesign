use std::{fmt, io};

use serde::Serialize;

pub const AGENT_SERVER_HOST: &str = "127.0.0.1";
pub const AGENT_SERVER_ASSISTANT_ID: &str = "agent";
pub const PREFERRED_AGENT_SERVER_PORT: u16 = 2024;

#[derive(Clone, PartialEq, Eq, Serialize)]
#[serde(transparent)]
pub struct AgentUiAccessToken(String);

impl fmt::Debug for AgentUiAccessToken {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("AgentUiAccessToken([REDACTED])")
    }
}

#[derive(Clone, PartialEq, Eq)]
pub struct AgentRuntimeAccessToken(String);

impl fmt::Debug for AgentRuntimeAccessToken {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("AgentRuntimeAccessToken([REDACTED])")
    }
}

#[derive(Clone, PartialEq, Eq)]
pub(crate) struct AgentServerApiToken(String);

impl fmt::Debug for AgentServerApiToken {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("AgentServerApiToken([REDACTED])")
    }
}

#[derive(Clone, Debug)]
pub(crate) struct AgentServerCredentials {
    pub ui_token: AgentUiAccessToken,
    pub runtime_token: AgentRuntimeAccessToken,
}

impl AgentServerCredentials {
    pub(crate) fn generate() -> Result<Self, AgentServerInternalError> {
        Self::generate_with(|bytes| {
            getrandom::fill(bytes)
                .map_err(|error| AgentServerInternalError::TokenGeneration(error.to_string()))
        })
    }

    fn generate_with<F>(mut fill: F) -> Result<Self, AgentServerInternalError>
    where
        F: FnMut(&mut [u8; 32]) -> Result<(), AgentServerInternalError>,
    {
        let mut ui = [0_u8; 32];
        let mut runtime = [0_u8; 32];
        fill(&mut ui)?;
        fill(&mut runtime)?;
        if runtime == ui {
            fill(&mut runtime)?;
        }
        if runtime == ui {
            return Err(AgentServerInternalError::TokenGeneration(
                "runtime token repeated the UI token".to_string(),
            ));
        }
        Ok(Self {
            ui_token: AgentUiAccessToken(encode_lower_hex(&ui)),
            runtime_token: AgentRuntimeAccessToken(encode_lower_hex(&runtime)),
        })
    }

    pub(crate) fn launch_config(
        &self,
        port: u16,
        api_server_endpoint: Option<ApiServerEndpoint>,
        api_server_agent_token: Option<AgentServerApiToken>,
    ) -> AgentServerLaunchConfig {
        AgentServerLaunchConfig {
            api_server_endpoint,
            api_server_agent_token,
            agent_server_url: format!("http://{AGENT_SERVER_HOST}:{port}"),
            ui_token: self.ui_token.clone(),
            runtime_token: self.runtime_token.clone(),
        }
    }
}

#[derive(Clone, Debug)]
pub(crate) struct AgentServerStartContext {
    pub api_server_endpoint: Option<ApiServerEndpoint>,
    pub api_server_agent_token: Option<AgentServerApiToken>,
    pub credentials: AgentServerCredentials,
}

impl AgentServerStartContext {
    #[cfg(test)]
    pub(crate) fn for_test(api_server_endpoint: Option<ApiServerEndpoint>) -> Self {
        Self {
            api_server_endpoint,
            api_server_agent_token: None,
            credentials: AgentServerCredentials {
                ui_token: AgentUiAccessToken::from_secret("test-ui-access-token"),
                runtime_token: AgentRuntimeAccessToken::from_secret("test-runtime-access-token"),
            },
        }
    }

    pub(crate) fn launch_config(&self, port: u16) -> AgentServerLaunchConfig {
        self.credentials.launch_config(
            port,
            self.api_server_endpoint.clone(),
            self.api_server_agent_token.clone(),
        )
    }
}

#[derive(Clone, Debug)]
pub(crate) struct AgentServerLaunchConfig {
    pub api_server_endpoint: Option<ApiServerEndpoint>,
    pub api_server_agent_token: Option<AgentServerApiToken>,
    pub agent_server_url: String,
    pub ui_token: AgentUiAccessToken,
    pub runtime_token: AgentRuntimeAccessToken,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ApiServerEndpoint(String);

impl ApiServerEndpoint {
    pub fn parse(value: &str) -> Result<Self, &'static str> {
        let port = value
            .strip_prefix("http://127.0.0.1:")
            .and_then(|suffix| suffix.parse::<u16>().ok())
            .filter(|port| *port != 0)
            .ok_or("API Server endpoint must be a loopback HTTP URL with a port")?;
        let canonical = format!("http://127.0.0.1:{port}");
        if value != canonical {
            return Err("API Server endpoint must use its canonical loopback form");
        }
        Ok(Self(canonical))
    }

    pub(crate) fn as_str(&self) -> &str {
        &self.0
    }
}

impl AgentServerApiToken {
    #[cfg(test)]
    pub(crate) fn from_secret(value: impl Into<String>) -> Self {
        Self(value.into())
    }

    pub(crate) fn secret(&self) -> &str {
        &self.0
    }
}

impl From<crate::api_server::AgentInternalApiToken> for AgentServerApiToken {
    fn from(value: crate::api_server::AgentInternalApiToken) -> Self {
        Self(value.secret().to_string())
    }
}

impl AgentUiAccessToken {
    pub fn from_secret(value: impl Into<String>) -> Self {
        Self(value.into())
    }

    pub(crate) fn secret(&self) -> &str {
        &self.0
    }
}

impl AgentRuntimeAccessToken {
    #[cfg(test)]
    pub(crate) fn from_secret(value: impl Into<String>) -> Self {
        Self(value.into())
    }

    pub(crate) fn secret(&self) -> &str {
        &self.0
    }
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct AgentServerConnection {
    pub agent_server_url: String,
    pub assistant_id: String,
    pub ui_access_token: AgentUiAccessToken,
}

impl AgentServerConnection {
    pub fn loopback(port: u16) -> Self {
        Self::loopback_with_ui_access_token(
            port,
            AgentUiAccessToken::from_secret("test-ui-access-token"),
        )
    }

    pub(crate) fn loopback_with_ui_access_token(
        port: u16,
        ui_access_token: AgentUiAccessToken,
    ) -> Self {
        Self {
            agent_server_url: format!("http://{AGENT_SERVER_HOST}:{port}"),
            assistant_id: AGENT_SERVER_ASSISTANT_ID.to_string(),
            ui_access_token,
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
    RuntimeReconciliationFailed,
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
    #[error("Agent Server token generation failed: {0}")]
    TokenGeneration(String),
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
            Self::DevelopmentEnvironment(_) | Self::TokenGeneration(_) => {
                AgentServerErrorCategory::DevelopmentEnvironmentUnavailable
            }
            Self::PortAllocation(_) => AgentServerErrorCategory::PortAllocationFailed,
            Self::Spawn(_) => AgentServerErrorCategory::SpawnFailed,
            Self::Process(_) | Self::Shutdown(_) => AgentServerErrorCategory::ServerExited,
        };
        AgentServerPublicError::for_category(category)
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

#[cfg(test)]
mod tests {
    use super::{AgentServerConnection, AgentServerCredentials};

    #[test]
    fn credentials_generate_independent_redacted_ui_and_runtime_values() {
        let credentials = AgentServerCredentials::generate().expect("generate credentials");
        assert_eq!(credentials.ui_token.secret().len(), 64);
        assert_eq!(credentials.runtime_token.secret().len(), 64);
        assert_ne!(
            credentials.ui_token.secret(),
            credentials.runtime_token.secret()
        );

        let debug = format!("{credentials:?}");
        assert!(!debug.contains(credentials.ui_token.secret()));
        assert!(!debug.contains(credentials.runtime_token.secret()));
        assert!(debug.contains("[REDACTED]"));
    }

    #[test]
    fn credentials_resample_the_runtime_value_when_a_test_rng_repeats_the_ui_value() {
        let mut calls = 0;
        let credentials = AgentServerCredentials::generate_with(|bytes| {
            calls += 1;
            bytes.fill(if calls == 3 { 2 } else { 1 });
            Ok(())
        })
        .expect("generate deterministic credentials");

        assert_eq!(calls, 3);
        assert_ne!(
            credentials.ui_token.secret(),
            credentials.runtime_token.secret()
        );
    }

    #[test]
    fn agent_connection_serializes_only_the_ui_token() {
        let credentials = AgentServerCredentials::generate().expect("generate credentials");
        let connection = AgentServerConnection::loopback_with_ui_access_token(
            8123,
            credentials.ui_token.clone(),
        );
        let serialized = serde_json::to_string(&connection).expect("serialize connection");
        assert!(serialized.contains(credentials.ui_token.secret()));
        assert!(!serialized.contains(credentials.runtime_token.secret()));
        assert!(!serialized.contains("apiServerAgentToken"));
    }
}
