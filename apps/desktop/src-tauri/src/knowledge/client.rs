use std::{future::Future, path::PathBuf, pin::Pin, time::Duration};

use reqwest::{redirect::Policy, Client, Response, StatusCode};
use serde::Serialize;
use uuid::Uuid;

use super::{
    types::{validate_ingestions, KnowledgeIngestionPolicy},
    KnowledgeCommandError, KnowledgeErrorCategory, KnowledgeIngestionView,
};
use crate::api_server::{PublicApiAccessToken, TauriInternalApiToken};

const CONNECT_TIMEOUT: Duration = Duration::from_secs(2);
const POLICY_TIMEOUT: Duration = Duration::from_secs(5);
const INTAKE_TIMEOUT: Duration = Duration::from_secs(2 * 60 * 60);
const MAX_RESPONSE_BYTES: usize = 1024 * 1024;

pub(crate) trait KnowledgeIntakeClient: Send + Sync + 'static {
    fn fetch_policy(
        &self,
        endpoint: &str,
        public_token: PublicApiAccessToken,
    ) -> Pin<
        Box<
            dyn Future<Output = Result<KnowledgeIngestionPolicy, KnowledgeCommandError>>
                + Send
                + '_,
        >,
    >;

    fn submit_files(
        &self,
        endpoint: &str,
        internal_token: TauriInternalApiToken,
        knowledge_base_id: Uuid,
        idempotency_key: Uuid,
        selected_paths: Vec<PathBuf>,
    ) -> Pin<
        Box<
            dyn Future<Output = Result<Vec<KnowledgeIngestionView>, KnowledgeCommandError>>
                + Send
                + '_,
        >,
    >;
}

pub(crate) struct LocalKnowledgeIntakeClient {
    client: Client,
}

impl LocalKnowledgeIntakeClient {
    pub(crate) fn new() -> Result<Self, KnowledgeCommandError> {
        Client::builder()
            // The API server is a Tauri-owned loopback service, not external traffic.
            .no_proxy()
            .redirect(Policy::none())
            .connect_timeout(CONNECT_TIMEOUT)
            .build()
            .map(|client| Self { client })
            .map_err(|_| {
                KnowledgeCommandError::for_category(KnowledgeErrorCategory::ApiUnavailable)
            })
    }
}

impl KnowledgeIntakeClient for LocalKnowledgeIntakeClient {
    fn fetch_policy(
        &self,
        endpoint: &str,
        public_token: PublicApiAccessToken,
    ) -> Pin<
        Box<
            dyn Future<Output = Result<KnowledgeIngestionPolicy, KnowledgeCommandError>>
                + Send
                + '_,
        >,
    > {
        let endpoint = endpoint.to_string();
        Box::pin(async move {
            let response = self
                .client
                .get(format!("{endpoint}/api/v1/knowledge-ingestion-policy"))
                .bearer_auth(public_token.secret())
                .timeout(POLICY_TIMEOUT)
                .send()
                .await
                .map_err(map_transport_error)?;
            require_status(response.status(), StatusCode::OK)?;
            let body = read_bounded(response).await?;
            serde_json::from_slice::<KnowledgeIngestionPolicy>(&body)
                .map_err(|_| contract_error())?
                .validate()
        })
    }

    fn submit_files(
        &self,
        endpoint: &str,
        internal_token: TauriInternalApiToken,
        knowledge_base_id: Uuid,
        idempotency_key: Uuid,
        selected_paths: Vec<PathBuf>,
    ) -> Pin<
        Box<
            dyn Future<Output = Result<Vec<KnowledgeIngestionView>, KnowledgeCommandError>>
                + Send
                + '_,
        >,
    > {
        let endpoint = endpoint.to_string();
        Box::pin(async move {
            #[derive(Serialize)]
            #[serde(rename_all = "camelCase")]
            struct LocalFileSelection {
                ordinal: usize,
                selected_path: String,
            }

            #[derive(Serialize)]
            #[serde(rename_all = "camelCase")]
            struct IntakeRequest {
                idempotency_key: Uuid,
                files: Vec<LocalFileSelection>,
            }

            let files = selected_paths
                .iter()
                .enumerate()
                .map(|(ordinal, path)| {
                    path.as_os_str()
                        .to_str()
                        .map(|selected_path| LocalFileSelection {
                            ordinal,
                            selected_path: selected_path.to_string(),
                        })
                        .ok_or_else(|| {
                            KnowledgeCommandError::for_category(
                                KnowledgeErrorCategory::SelectionRejected,
                            )
                        })
                })
                .collect::<Result<Vec<_>, _>>()?;
            let request = IntakeRequest {
                idempotency_key,
                files,
            };
            let url = format!(
                "{endpoint}/api/internal/v1/knowledge-bases/{knowledge_base_id}/ingestions"
            );

            let mut retried_timeout = false;
            let response = loop {
                match self
                    .client
                    .post(&url)
                    .bearer_auth(internal_token.secret())
                    .timeout(INTAKE_TIMEOUT)
                    .json(&request)
                    .send()
                    .await
                {
                    Ok(response) => break response,
                    Err(error) if error.is_timeout() && !retried_timeout => {
                        retried_timeout = true;
                    }
                    Err(error) => return Err(map_transport_error(error)),
                }
            };
            require_status(response.status(), StatusCode::OK)?;
            let body = read_bounded(response).await?;
            let ingestions = serde_json::from_slice::<Vec<KnowledgeIngestionView>>(&body)
                .map_err(|_| contract_error())?;
            validate_ingestions(&ingestions, knowledge_base_id, selected_paths.len())?;
            Ok(ingestions)
        })
    }
}

async fn read_bounded(mut response: Response) -> Result<Vec<u8>, KnowledgeCommandError> {
    if response
        .content_length()
        .is_some_and(|length| length > MAX_RESPONSE_BYTES as u64)
    {
        return Err(contract_error());
    }
    let mut body = Vec::new();
    while let Some(chunk) = response.chunk().await.map_err(|_| contract_error())? {
        if body.len().saturating_add(chunk.len()) > MAX_RESPONSE_BYTES {
            return Err(contract_error());
        }
        body.extend_from_slice(&chunk);
    }
    Ok(body)
}

fn require_status(actual: StatusCode, expected: StatusCode) -> Result<(), KnowledgeCommandError> {
    if actual == expected {
        return Ok(());
    }
    let category = match actual {
        StatusCode::UNAUTHORIZED
        | StatusCode::FORBIDDEN
        | StatusCode::NOT_FOUND
        | StatusCode::CONFLICT
        | StatusCode::UNPROCESSABLE_ENTITY => KnowledgeErrorCategory::IntakeRejected,
        StatusCode::INTERNAL_SERVER_ERROR
        | StatusCode::BAD_GATEWAY
        | StatusCode::SERVICE_UNAVAILABLE
        | StatusCode::GATEWAY_TIMEOUT => KnowledgeErrorCategory::ApiUnavailable,
        _ => KnowledgeErrorCategory::ContractViolation,
    };
    Err(KnowledgeCommandError::for_category(category))
}

fn map_transport_error(error: reqwest::Error) -> KnowledgeCommandError {
    KnowledgeCommandError::for_category(if error.is_timeout() {
        KnowledgeErrorCategory::RequestTimeout
    } else {
        KnowledgeErrorCategory::ApiUnavailable
    })
}

fn contract_error() -> KnowledgeCommandError {
    KnowledgeCommandError::for_category(KnowledgeErrorCategory::ContractViolation)
}

#[cfg(test)]
mod tests {
    use tokio::io::{AsyncReadExt, AsyncWriteExt};

    use super::{read_bounded, require_status, MAX_RESPONSE_BYTES};
    use crate::knowledge::KnowledgeErrorCategory;

    async fn response_for(raw_response: Vec<u8>) -> reqwest::Response {
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind test listener");
        let address = listener.local_addr().expect("test listener address");
        let server = tokio::spawn(async move {
            let (mut stream, _) = listener.accept().await.expect("accept test request");
            let mut request = Vec::new();
            loop {
                let mut chunk = [0_u8; 1024];
                let count = stream.read(&mut chunk).await.expect("read test request");
                assert!(count > 0, "test request closed before its headers");
                request.extend_from_slice(&chunk[..count]);
                assert!(request.len() <= 8192, "test request headers are bounded");
                if request.windows(4).any(|window| window == b"\r\n\r\n") {
                    break;
                }
            }
            stream
                .write_all(&raw_response)
                .await
                .expect("write test response");
        });
        let client = reqwest::Client::builder()
            .no_proxy()
            .build()
            .expect("build direct loopback test client");
        let response = client
            .get(format!("http://{address}"))
            .send()
            .await
            .expect("receive test response");
        server.await.expect("test server task");
        response
    }

    #[tokio::test]
    async fn response_reader_rejects_declared_and_streamed_bodies_over_one_mib() {
        let declared = format!(
            "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
            MAX_RESPONSE_BYTES + 1
        )
        .into_bytes();
        let error = read_bounded(response_for(declared).await)
            .await
            .expect_err("declared oversized response");
        assert_eq!(error.category, KnowledgeErrorCategory::ContractViolation);

        let oversized = vec![b'x'; MAX_RESPONSE_BYTES + 1];
        let mut streamed = b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n".to_vec();
        streamed.extend_from_slice(&oversized);
        let error = read_bounded(response_for(streamed).await)
            .await
            .expect_err("streamed oversized response");
        assert_eq!(error.category, KnowledgeErrorCategory::ContractViolation);
    }

    #[test]
    fn backend_statuses_map_to_path_free_public_categories() {
        let rejected = require_status(
            reqwest::StatusCode::UNPROCESSABLE_ENTITY,
            reqwest::StatusCode::OK,
        )
        .expect_err("unprocessable intake rejected");
        assert_eq!(rejected.category, KnowledgeErrorCategory::IntakeRejected);
        assert!(!rejected.retryable);
        let unavailable = require_status(
            reqwest::StatusCode::SERVICE_UNAVAILABLE,
            reqwest::StatusCode::OK,
        )
        .expect_err("unavailable backend");
        assert_eq!(unavailable.category, KnowledgeErrorCategory::ApiUnavailable);
        assert!(unavailable.retryable);
        let serialized = serde_json::to_string(&unavailable).expect("serialize safe error");
        assert!(!serialized.contains(['/', '\\']));
    }
}
