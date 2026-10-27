//! Package-neutral authenticated attachment client and Host snapshot contracts.

use std::time::Duration;

use reqwest::{redirect::Policy, Client, StatusCode};
use serde::{Deserialize, Serialize};

use super::types::{valid_connector_id, PluginError, MAX_REVISION};

const MAX_RESPONSE: u64 = 4 * 1024 * 1024;

pub struct AgentPluginClient {
    endpoint: String,
    runtime_token: String,
    client: Client,
}

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct HostRevision<'a> {
    schema_version: u32,
    host_generation: &'a str,
    revision: u64,
}

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
struct DrainRequest {
    expected_generation: u64,
    expected_revision: u64,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RegistryStatus {
    pub schema_version: u32,
    pub host_generation: Option<String>,
    pub revision: u64,
    pub lease_active: bool,
    pub connectors: Vec<ConnectorStatus>,
}

/// Liveness only; expiry never authorizes replay of a maintenance or tool request.
#[derive(Debug, PartialEq, Eq)]
pub(crate) enum LeaseRenewal {
    Active(RegistryStatus),
    Expired,
    RegistryReset,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConnectorStatus {
    pub connector_instance_id: String,
    pub generation: u64,
    pub status: String,
    pub in_flight: u64,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct DrainStatus {
    pub schema_version: u32,
    pub in_flight: u64,
    pub status: String,
}

impl AgentPluginClient {
    pub fn new(endpoint: &str, runtime_token: String) -> Result<Self, PluginError> {
        let port = endpoint
            .strip_prefix("http://127.0.0.1:")
            .and_then(|value| value.parse::<u16>().ok())
            .filter(|port| *port != 0)
            .ok_or(PluginError::InvalidContract)?;
        if endpoint != format!("http://127.0.0.1:{port}")
            || runtime_token.len() < 32
            || runtime_token.len() > 512
            || !runtime_token
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
        {
            return Err(PluginError::InvalidContract);
        }
        let client = Client::builder()
            .no_proxy()
            .redirect(Policy::none())
            .connect_timeout(Duration::from_secs(2))
            .timeout(Duration::from_secs(10))
            .build()
            .map_err(|_| PluginError::AgentUnavailable)?;
        Ok(Self {
            endpoint: endpoint.into(),
            runtime_token,
            client,
        })
    }

    pub async fn renew(
        &self,
        host_generation: &str,
        revision: u64,
    ) -> Result<RegistryStatus, PluginError> {
        validate_host(host_generation, revision)?;
        self.request(
            self.client
                .post(format!("{}/plugin-runtime/renew", self.endpoint))
                .json(&HostRevision {
                    schema_version: 1,
                    host_generation,
                    revision,
                }),
        )
        .await
    }

    pub(crate) async fn renew_liveness(
        &self,
        host_generation: &str,
        revision: u64,
    ) -> Result<LeaseRenewal, PluginError> {
        validate_host(host_generation, revision)?;
        let response = self
            .send_request(
                self.client
                    .post(format!("{}/plugin-runtime/renew", self.endpoint))
                    .json(&HostRevision {
                        schema_version: 1,
                        host_generation,
                        revision,
                    }),
            )
            .await?;
        if response.status() == StatusCode::CONFLICT {
            let category = Self::conflict_category(response).await?;
            #[cfg(debug_assertions)]
            eprintln!(
                "[plugins][publication] renewRejected revision={revision}, category={}",
                match category.as_str() {
                    "leaseExpired" => "leaseExpired",
                    "staleRevision" => "staleRevision",
                    _ => "other",
                }
            );
            return match category.as_str() {
                "leaseExpired" => Ok(LeaseRenewal::Expired),
                "staleRevision" if self.registry_is_reset().await => {
                    Ok(LeaseRenewal::RegistryReset)
                }
                _ => Err(PluginError::AttachmentRejected),
            };
        }
        self.decode_response(response)
            .await
            .map(LeaseRenewal::Active)
    }

    async fn registry_is_reset(&self) -> bool {
        // A stale Host publication alone is not evidence of a worker reset.
        // Confirm the existing typed empty registry before preparing a new
        // current snapshot; never replay an old publication or engineering work.
        matches!(
            self.request::<RegistryStatus>(
                self.client.get(format!("{}/plugin-runtime/status", self.endpoint))
            ).await,
            Ok(status) if status.schema_version == 1
                && status.host_generation.is_none()
                && status.revision == 0
                && !status.lease_active
                && status.connectors.is_empty()
        )
    }

    // The two recovery routes recognize only their exact, bounded error shape;
    // malformed/oversized errors and arbitrary stale revisions stay rejected.
    async fn conflict_category(mut response: reqwest::Response) -> Result<String, PluginError> {
        if response
            .content_length()
            .is_some_and(|length| length > 1024)
        {
            return Err(PluginError::AttachmentRejected);
        }
        let mut bytes = Vec::new();
        while let Some(chunk) = response
            .chunk()
            .await
            .map_err(|_| PluginError::AgentUnavailable)?
        {
            if bytes.len() + chunk.len() > 1024 {
                return Err(PluginError::AttachmentRejected);
            }
            bytes.extend_from_slice(&chunk);
        }
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct Failure {
            error: Category,
        }
        #[derive(Deserialize)]
        #[serde(deny_unknown_fields)]
        struct Category {
            category: String,
        }
        serde_json::from_slice::<Failure>(&bytes)
            .map(|value| value.error.category)
            .map_err(|_| PluginError::AttachmentRejected)
    }

    pub(crate) async fn snapshot_receipt(
        &self,
        snapshot: &super::agent_contract_generated::HostSnapshotV2,
    ) -> Result<Option<RegistryStatus>, PluginError> {
        let bytes = super::agent_contract_validation::encode_private_control(snapshot)?;
        let response = self
            .send_request(
                self.client
                    .post(format!("{}/plugin-runtime/host-snapshot", self.endpoint))
                    .header("Content-Type", "application/json")
                    .body(bytes),
            )
            .await?;
        if response.status() == StatusCode::CONFLICT {
            return match Self::conflict_category(response).await?.as_str() {
                "snapshotNotAccepted" => Ok(None),
                _ => Err(PluginError::AttachmentRejected),
            };
        }
        self.decode_response(response).await.map(Some)
    }

    pub async fn publish_installation(
        &self,
        publication: &super::agent_contract_generated::InstalledPluginSubmissionV1,
    ) -> Result<RegistryStatus, PluginError> {
        let bytes = super::agent_contract_validation::encode_private_control(publication)?;
        let value: serde_json::Value =
            serde_json::from_slice(&bytes).map_err(|_| PluginError::InvalidContract)?;
        let package_id = value["identity"]["packageId"]
            .as_str()
            .ok_or(PluginError::InvalidContract)?;
        self.request(
            self.client
                .put(format!(
                    "{}/plugin-runtime/installations/{package_id}",
                    self.endpoint
                ))
                .header("Content-Type", "application/json")
                .body(bytes),
        )
        .await
    }

    pub async fn replace_v2(
        &self,
        snapshot: &super::agent_contract_generated::HostSnapshotV2,
    ) -> Result<RegistryStatus, PluginError> {
        let bytes = super::agent_contract_validation::encode_private_control(snapshot)?;
        self.request(
            self.client
                .put(format!("{}/plugin-runtime/host-snapshot", self.endpoint))
                .header("Content-Type", "application/json")
                .body(bytes),
        )
        .await
    }

    pub async fn drain(
        &self,
        connector: &str,
        generation: u64,
        revision: u64,
    ) -> Result<DrainStatus, PluginError> {
        if !valid_connector_id(connector)
            || generation == 0
            || generation > MAX_REVISION
            || revision == 0
            || revision > MAX_REVISION
        {
            return Err(PluginError::InvalidContract);
        }
        self.request(
            self.client
                .post(format!(
                    "{}/plugin-runtime/connectors/{connector}/drain",
                    self.endpoint
                ))
                .json(&DrainRequest {
                    expected_generation: generation,
                    expected_revision: revision,
                }),
        )
        .await
    }

    pub async fn request_maintenance(
        &self,
        request: &super::agent_contract_generated::MaintenanceRequestV1,
    ) -> Result<super::agent_contract_generated::MaintenanceDecisionV1, PluginError> {
        let bytes = super::agent_contract_validation::encode_private_control(request)?;
        let value: serde_json::Value =
            serde_json::from_slice(&bytes).map_err(|_| PluginError::InvalidContract)?;
        let package_id = value["resource"]["identity"]["packageId"]
            .as_str()
            .ok_or(PluginError::InvalidContract)?;
        let response: serde_json::Value = self
            .request(
                self.client
                    .post(format!(
                        "{}/plugin-runtime/packages/{package_id}/maintenance",
                        self.endpoint
                    ))
                    .json(request),
            )
            .await?;
        super::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&response).map_err(|_| PluginError::AttachmentRejected)?,
        )
    }

    pub async fn complete_maintenance(
        &self,
        request: &super::agent_contract_generated::MaintenanceCompletionV1,
    ) -> Result<super::agent_contract_generated::MaintenanceDecisionV1, PluginError> {
        let bytes = super::agent_contract_validation::encode_private_control(request)?;
        let value: serde_json::Value =
            serde_json::from_slice(&bytes).map_err(|_| PluginError::InvalidContract)?;
        let package_id = value["resource"]["identity"]["packageId"]
            .as_str()
            .ok_or(PluginError::InvalidContract)?;
        let response: serde_json::Value = self
            .request(
                self.client
                    .put(format!(
                        "{}/plugin-runtime/packages/{package_id}/maintenance",
                        self.endpoint
                    ))
                    .json(request),
            )
            .await?;
        super::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&response).map_err(|_| PluginError::AttachmentRejected)?,
        )
    }

    /// Only the Host role fixed application-info route may borrow a maintenance operation.
    pub async fn verify_read_only(
        &self,
        connector_id: &str,
        request: &super::agent_contract_generated::RfemDiagnosticV2,
    ) -> Result<super::agent_contract_generated::DiagnosticResponseV2, PluginError> {
        if !valid_connector_id(connector_id) {
            return Err(PluginError::InvalidContract);
        }
        let bytes = super::agent_contract_validation::encode_private_control(request)?;
        let expected: serde_json::Value =
            serde_json::from_slice(&bytes).map_err(|_| PluginError::InvalidContract)?;
        let response: serde_json::Value = self
            .request(
                self.client
                    .post(format!(
                        "{}/plugin-runtime/connectors/{connector_id}/diagnostics/application-info",
                        self.endpoint
                    ))
                    // The Agent bounds discovery plus this one read at 15s.
                    // Allow its typed outcome and cleanup to return before the
                    // caller records transport uncertainty. No request is retried.
                    .timeout(Duration::from_secs(20))
                    .json(request),
            )
            .await?;
        for (actual, expected_key) in [
            ("operationId", "operationId"),
            ("generation", "expectedGeneration"),
            ("revision", "expectedRevision"),
            ("secretRevision", "expectedSecretRevision"),
            ("resourceRevision", "expectedResourceRevision"),
            ("kind", "kind"),
        ] {
            if response[actual] != expected[expected_key] {
                return Err(PluginError::AttachmentRejected);
            }
        }
        super::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&response).map_err(|_| PluginError::AttachmentRejected)?,
        )
    }

    /// Close Agent admission and wait for the connector's admitted executions to leave the
    /// bounded drain window. Repeating the drain request is safe: the Agent registry keeps the
    /// connector draining and returns the current in-flight count.
    pub async fn drain_until_idle(
        &self,
        connector: &str,
        generation: u64,
        revision: u64,
        timeout: Duration,
    ) -> Result<(), PluginError> {
        if timeout.is_zero() {
            return Err(PluginError::PluginBusy);
        }
        let deadline = tokio::time::Instant::now() + timeout;
        loop {
            let status =
                tokio::time::timeout_at(deadline, self.drain(connector, generation, revision))
                    .await
                    .map_err(|_| PluginError::PluginBusy)??;
            if status.in_flight == 0 {
                return Ok(());
            }
            let now = tokio::time::Instant::now();
            if now >= deadline {
                return Err(PluginError::PluginBusy);
            }
            tokio::time::sleep(Duration::from_millis(50).min(deadline - now)).await;
        }
    }

    async fn request<T: for<'de> Deserialize<'de>>(
        &self,
        request: reqwest::RequestBuilder,
    ) -> Result<T, PluginError> {
        self.decode_response(self.send_request(request).await?)
            .await
    }

    async fn send_request(
        &self,
        request: reqwest::RequestBuilder,
    ) -> Result<reqwest::Response, PluginError> {
        request
            .bearer_auth(&self.runtime_token)
            .send()
            .await
            .map_err(|_error| {
                #[cfg(any(test, debug_assertions))]
                {
                    let error = &_error;
                    let mut source = std::error::Error::source(&error);
                    let mut reason = "unclassified";
                    while let Some(value) = source {
                        let text = value.to_string().to_ascii_lowercase();
                        if text.contains("connection reset") { reason = "connectionReset"; }
                        else if text.contains("broken pipe") { reason = "brokenPipe"; }
                        else if text.contains("incomplete message") { reason = "incompleteMessage"; }
                        else if text.contains("connection closed") { reason = "connectionClosed"; }
                        else if text.contains("canceled") || text.contains("cancelled") { reason = "canceled"; }
                        source = value.source();
                    }
                    eprintln!("control transport failure: timeout={}, connect={}, body={}, request={}, reason={reason}",
                        error.is_timeout(), error.is_connect(), error.is_body(), error.is_request());
                }
                PluginError::AgentUnavailable
            })
    }

    async fn decode_response<T: for<'de> Deserialize<'de>>(
        &self,
        response: reqwest::Response,
    ) -> Result<T, PluginError> {
        if response.status() != StatusCode::OK {
            let server_error = response.status().is_server_error();
            #[cfg(any(test, debug_assertions))]
            {
                let mut response = response;
                let status = response.status().as_u16();
                let mut bytes = Vec::new();
                while let Ok(Some(chunk)) = response.chunk().await {
                    if bytes.len() + chunk.len() > 1024 {
                        break;
                    }
                    bytes.extend_from_slice(&chunk);
                }
                let category = serde_json::from_slice::<serde_json::Value>(&bytes)
                    .ok()
                    .and_then(|value| value["error"]["category"].as_str().map(str::to_owned))
                    .filter(|value| {
                        matches!(
                            value.as_str(),
                            "resourceUnverifiable"
                                | "maintenanceOperationMismatch"
                                | "invalidRequest"
                                | "staleRevision"
                                | "inventoryMismatch"
                                | "resourceBusy"
                                | "generationChanged"
                                | "staleExecutionObservation"
                                | "unknownExecutionResource"
                                | "incompleteInstallationInventory"
                                | "resourceNotReady"
                                | "leaseExpired"
                                | "forbidden"
                        )
                    });
                eprintln!(
                    "[plugins][agent-control] status={status}, safeCategory={}",
                    category.as_deref().unwrap_or("unclassified")
                );
            }
            return Err(if server_error {
                PluginError::AgentUnavailable
            } else {
                PluginError::AttachmentRejected
            });
        }
        if response
            .content_length()
            .is_some_and(|length| length > MAX_RESPONSE)
        {
            return Err(PluginError::AttachmentRejected);
        }
        let bytes = response
            .bytes()
            .await
            .map_err(|_| PluginError::AgentUnavailable)?;
        if bytes.len() as u64 > MAX_RESPONSE {
            return Err(PluginError::AttachmentRejected);
        }
        serde_json::from_slice(&bytes).map_err(|_| PluginError::AttachmentRejected)
    }
}

fn validate_host(host: &str, revision: u64) -> Result<(), PluginError> {
    let parsed = uuid::Uuid::parse_str(host).map_err(|_| PluginError::InvalidContract)?;
    if parsed.hyphenated().to_string() != host {
        return Err(PluginError::InvalidContract);
    }
    if revision == 0 || revision > MAX_REVISION {
        return Err(PluginError::InvalidContract);
    }
    Ok(())
}

#[cfg(test)]
mod lease_renewal_tests {
    use super::*;
    use tokio::io::{AsyncReadExt, AsyncWriteExt};

    async fn stale_then_status(code: u16, body: &str) -> Result<LeaseRenewal, PluginError> {
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
        let body = body.to_owned();
        let server = tokio::spawn(async move {
            let (mut stream, _) = listener.accept().await.unwrap();
            let mut request = [0; 65536];
            let count = stream.read(&mut request).await.unwrap();
            assert!(String::from_utf8_lossy(&request[..count])
                .starts_with("POST /plugin-runtime/renew HTTP/1.1"));
            let denial = r#"{"error":{"category":"staleRevision"}}"#;
            stream.write_all(format!("HTTP/1.1 409 Conflict\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{denial}", denial.len()).as_bytes()).await.unwrap();
            drop(stream);
            // Before the fix, the strict stale denial returns immediately.
            let Ok(Ok((mut stream, _))) =
                tokio::time::timeout(Duration::from_millis(250), listener.accept()).await
            else {
                return;
            };
            let count = stream.read(&mut request).await.unwrap();
            let request = String::from_utf8_lossy(&request[..count]);
            assert!(request.starts_with("GET /plugin-runtime/status HTTP/1.1"));
            assert!(request
                .to_ascii_lowercase()
                .contains("authorization: bearer test-runtime-token-0123456789abcdef0123456789"));
            stream.write_all(format!("HTTP/1.1 {code} Test\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}", body.len()).as_bytes()).await.unwrap();
        });
        let client = AgentPluginClient::new(
            &endpoint,
            "test-runtime-token-0123456789abcdef0123456789".into(),
        )
        .unwrap();
        let result = client
            .renew_liveness("123e4567-e89b-12d3-a456-426614174000", 7)
            .await;
        server.await.unwrap();
        result
    }

    #[tokio::test]
    async fn exact_stale_revision_with_typed_empty_registry_allows_current_publication() {
        let result = stale_then_status(200, r#"{"schemaVersion":1,"hostGeneration":null,"revision":0,"leaseActive":false,"connectors":[]}"#).await;
        assert_eq!(result, Ok(LeaseRenewal::RegistryReset));
    }

    #[tokio::test]
    async fn stale_revision_cannot_recover_from_nonempty_or_invalid_status() {
        let empty = serde_json::json!({"schemaVersion":1,"hostGeneration":null,"revision":0,"leaseActive":false,"connectors":[]});
        for (key, value) in [
            ("schemaVersion", serde_json::json!(2)),
            (
                "hostGeneration",
                serde_json::json!("123e4567-e89b-12d3-a456-426614174000"),
            ),
            ("revision", serde_json::json!(1)),
            ("leaseActive", serde_json::json!(true)),
            (
                "connectors",
                serde_json::json!([{"connectorInstanceId":"ci_0123456789abcdef0123456789abcdef","generation":1,"status":"attached","inFlight":0}]),
            ),
            ("unexpected", serde_json::json!(true)),
        ] {
            let mut invalid = empty.clone();
            invalid[key] = value;
            assert_eq!(
                stale_then_status(200, &invalid.to_string()).await,
                Err(PluginError::AttachmentRejected)
            );
        }
        for body in ["not-json", "{}", r#"{"schemaVersion":1}"#] {
            assert_eq!(
                stale_then_status(200, body).await,
                Err(PluginError::AttachmentRejected)
            );
        }
        for code in [403, 409, 503] {
            assert_eq!(
                stale_then_status(code, &empty.to_string()).await,
                Err(PluginError::AttachmentRejected)
            );
        }
    }

    async fn reply(status: u16, body: &str) -> Result<LeaseRenewal, PluginError> {
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
        let body = body.to_owned();
        let server = tokio::spawn(async move {
            let (mut stream, _) = listener.accept().await.unwrap();
            let mut request = vec![0; 65536];
            let length = stream.read(&mut request).await.unwrap();
            let request = String::from_utf8_lossy(&request[..length]);
            assert!(request.starts_with("POST /plugin-runtime/renew HTTP/1.1"));
            assert!(request.contains("\"revision\":7"));
            stream.write_all(format!("HTTP/1.1 {status} Test\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}", body.len()).as_bytes()).await.unwrap();
        });
        let client = AgentPluginClient::new(
            &endpoint,
            "test-runtime-token-0123456789abcdef0123456789".into(),
        )
        .unwrap();
        let result = client
            .renew_liveness("123e4567-e89b-12d3-a456-426614174000", 7)
            .await;
        server.await.unwrap();
        result
    }

    #[tokio::test]
    async fn exact_conflict_expiry_is_a_liveness_outcome_only() {
        assert_eq!(
            reply(409, r#"{"error":{"category":"leaseExpired"}}"#).await,
            Ok(LeaseRenewal::Expired)
        );
    }

    #[tokio::test]
    async fn other_denials_and_malformed_expiry_cannot_enable_recovery() {
        for body in [
            r#"{"error":{"category":"staleRevision"}}"#,
            r#"{"error":{"category":"hostRevoked"}}"#,
            r#"{"error":{"category":"leaseExpired","unexpected":true}}"#,
            r#"{"error":{"category":"leaseExpired"},"unexpected":true}"#,
            r#"{"error":{"category":"leaseExpired"}} trailing"#,
        ] {
            assert_eq!(reply(409, body).await, Err(PluginError::AttachmentRejected));
        }
        assert_eq!(
            reply(403, r#"{"error":{"category":"leaseExpired"}}"#).await,
            Err(PluginError::AttachmentRejected)
        );
        assert_eq!(
            reply(503, r#"{"error":{"category":"leaseExpired"}}"#).await,
            Err(PluginError::AgentUnavailable)
        );
        let oversized = format!(
            "{}{}",
            r#"{"error":{"category":"leaseExpired"}}"#,
            " ".repeat(1024)
        );
        assert_eq!(
            reply(409, &oversized).await,
            Err(PluginError::AttachmentRejected)
        );
    }

    #[tokio::test]
    async fn successful_renewal_preserves_registry_status() {
        let result = reply(200, r#"{"schemaVersion":1,"hostGeneration":"123e4567-e89b-12d3-a456-426614174000","revision":7,"leaseActive":true,"connectors":[]}"#).await.unwrap();
        assert!(matches!(
            result,
            LeaseRenewal::Active(RegistryStatus {
                revision: 7,
                lease_active: true,
                ..
            })
        ));
    }
}
