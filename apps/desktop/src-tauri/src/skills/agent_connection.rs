use std::time::Duration;

use reqwest::{redirect::Policy, Client, StatusCode};

use super::{snapshot::SkillHostSnapshotV1, types::SkillPublicError};

pub use super::agent_contract_generated::{
    SkillActivationItemV1 as SkillAgentItemV1, SkillActivationStatusV1 as SkillAgentStatusV1,
};

#[derive(Clone)]
pub struct AgentSkillClient {
    endpoint: String,
    token: String,
    client: Client,
}

impl AgentSkillClient {
    pub fn new(endpoint: &str, token: String) -> Result<Self, SkillPublicError> {
        let port = endpoint
            .strip_prefix("http://127.0.0.1:")
            .and_then(|value| value.parse::<u16>().ok())
            .filter(|value| *value != 0)
            .ok_or_else(|| SkillPublicError::new("invalidEndpoint"))?;
        if endpoint != format!("http://127.0.0.1:{port}")
            || token.len() < 32
            || token.len() > 512
            || !token
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'_')
        {
            return Err(SkillPublicError::new("invalidEndpoint"));
        }
        let client = Client::builder()
            .no_proxy()
            .redirect(Policy::none())
            .connect_timeout(Duration::from_secs(2))
            .timeout(Duration::from_secs(15))
            .build()
            .map_err(|_| SkillPublicError::new("agentUnavailable"))?;
        Ok(Self {
            endpoint: endpoint.into(),
            token,
            client,
        })
    }

    pub async fn publish(
        &self,
        snapshot: &SkillHostSnapshotV1,
    ) -> Result<SkillAgentStatusV1, SkillPublicError> {
        let response = self
            .client
            .put(format!("{}/skill-runtime/host-snapshot", self.endpoint))
            .bearer_auth(&self.token)
            .json(snapshot)
            .send()
            .await
            .map_err(|_| SkillPublicError::new("agentUnavailable"))?;
        if response.status() != StatusCode::OK {
            let status = response.status();
            let bytes = response.bytes().await.unwrap_or_default();
            let category = if bytes.len() <= 4096 {
                serde_json::from_slice::<serde_json::Value>(&bytes)
                    .ok()
                    .and_then(|value| {
                        value
                            .pointer("/error/category")
                            .and_then(|item| item.as_str())
                            .map(str::to_owned)
                    })
            } else {
                None
            };
            let category = category.as_deref().filter(|value| {
                matches!(
                    *value,
                    "digestMismatch"
                        | "invalidRequest"
                        | "requestTooLarge"
                        | "revisionConflict"
                        | "trustRequired"
                )
            });
            return Err(SkillPublicError::new(category.unwrap_or(
                if status == StatusCode::CONFLICT {
                    "revisionConflict"
                } else {
                    "agentUnavailable"
                },
            )));
        }
        if response
            .content_length()
            .is_some_and(|length| length > 65536)
        {
            return Err(SkillPublicError::new("invalidAgentResponse"));
        }
        let bytes = response
            .bytes()
            .await
            .map_err(|_| SkillPublicError::new("invalidAgentResponse"))?;
        if bytes.len() > 65536 {
            return Err(SkillPublicError::new("invalidAgentResponse"));
        }
        let status: SkillAgentStatusV1 = serde_json::from_slice(&bytes)
            .map_err(|_| SkillPublicError::new("invalidAgentResponse"))?;
        if status.host_generation.as_deref() != Some(snapshot.host_generation.as_str())
            || status
                .host_revision
                .and_then(|revision| u64::try_from(revision).ok())
                != Some(snapshot.revision)
            || status.skills.len() != snapshot.skills.len()
            || snapshot.skills.iter().any(|skill| {
                !status.skills.iter().any(|item| {
                    item.id.as_str() == skill.id.as_str()
                        && item.digest.as_str() == skill.digest.as_str()
                        && item.synced
                        && item.enabled
                })
            })
        {
            return Err(SkillPublicError::new("invalidAgentResponse"));
        }
        Ok(status)
    }

    /// Read back the exact generation, revision and contents before any retry.
    pub async fn is_acknowledged(
        &self,
        snapshot: &SkillHostSnapshotV1,
    ) -> Result<bool, SkillPublicError> {
        let response = self
            .client
            .get(format!("{}/skill-runtime/status", self.endpoint))
            .bearer_auth(&self.token)
            .send()
            .await
            .map_err(|_| SkillPublicError::new("agentUnavailable"))?;
        if response.status() != StatusCode::OK {
            return Err(SkillPublicError::new("agentUnavailable"));
        }
        if response
            .content_length()
            .is_some_and(|length| length > 65536)
        {
            return Err(SkillPublicError::new("invalidAgentResponse"));
        }
        let bytes = response
            .bytes()
            .await
            .map_err(|_| SkillPublicError::new("invalidAgentResponse"))?;
        if bytes.len() > 65536 {
            return Err(SkillPublicError::new("invalidAgentResponse"));
        }
        let status: SkillAgentStatusV1 = serde_json::from_slice(&bytes)
            .map_err(|_| SkillPublicError::new("invalidAgentResponse"))?;
        Ok(
            status.host_generation.as_deref() == Some(snapshot.host_generation.as_str())
                && status
                    .host_revision
                    .and_then(|revision| u64::try_from(revision).ok())
                    == Some(snapshot.revision)
                && status.skills.len() == snapshot.skills.len()
                && snapshot.skills.iter().all(|skill| {
                    status.skills.iter().any(|item| {
                        item.id.as_str() == skill.id.as_str()
                            && item.digest.as_str() == skill.digest.as_str()
                            && item.synced
                            && item.enabled
                    })
                }),
        )
    }
}
