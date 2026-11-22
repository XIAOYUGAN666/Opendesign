use std::{future::Future, path::PathBuf, pin::Pin, time::Duration};

use reqwest::{redirect::Policy, Client, Response, StatusCode};
use serde::Serialize;
use uuid::Uuid;

use super::api_contract_generated::{
    KnowledgeDownloadView, KnowledgeImageIntakeView, LocalFileSelection,
    VersionedLocalFileIngestionRequest,
};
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
        replace_document_id: Option<Uuid>,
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

    pub(crate) async fn download_info(
        &self,
        endpoint: &str,
        token: PublicApiAccessToken,
        base: Uuid,
        document: Uuid,
        version: Uuid,
    ) -> Result<KnowledgeDownloadView, KnowledgeCommandError> {
        let response = self.client.get(format!("{endpoint}/api/v1/knowledge-bases/{base}/documents/{document}/versions/{version}/download")).bearer_auth(token.secret()).timeout(POLICY_TIMEOUT).send().await.map_err(map_transport_error)?;
        require_status(response.status(), StatusCode::OK)?;
        let info: KnowledgeDownloadView =
            serde_json::from_slice(&read_bounded(response).await?).map_err(|_| contract_error())?;
        if info.version_id != version
            || info.size_bytes < 0
            || info.sha256.len() != 64
            || !info.sha256.bytes().all(|b| b.is_ascii_hexdigit())
            || info.filename.is_empty()
            || info.filename.len() > 1024
            || info.filename.contains(['/', '\\', ':'])
            || info.filename.chars().any(char::is_control)
            || matches!(info.filename.as_str(), "." | "..")
        {
            return Err(contract_error());
        }
        Ok(info)
    }

    pub(crate) async fn save_original(
        &self,
        endpoint: &str,
        token: PublicApiAccessToken,
        base: Uuid,
        document: Uuid,
        info: &KnowledgeDownloadView,
        destination: PathBuf,
    ) -> Result<(), KnowledgeCommandError> {
        let response = self.client.get(format!("{endpoint}/api/v1/knowledge-bases/{base}/documents/{document}/versions/{}/assets/{}", info.version_id, info.asset_id)).bearer_auth(token.secret()).timeout(INTAKE_TIMEOUT).send().await.map_err(map_transport_error)?;
        require_status(response.status(), StatusCode::OK)?;
        save_verified_response(response, info, destination).await
    }

    pub(crate) async fn submit_image(
        &self,
        endpoint: &str,
        token: TauriInternalApiToken,
        base: Uuid,
        document: Uuid,
        key: Uuid,
        path: PathBuf,
    ) -> Result<KnowledgeImageIntakeView, KnowledgeCommandError> {
        let selected_path = path.to_str().ok_or_else(contract_error)?;
        let response = self.client.post(format!("{endpoint}/api/internal/v1/knowledge-bases/{base}/documents/{document}/image-intakes")).bearer_auth(token.secret()).timeout(INTAKE_TIMEOUT).json(&serde_json::json!({"idempotencyKey": key, "selectedPath": selected_path})).send().await.map_err(map_transport_error)?;
        require_status(response.status(), StatusCode::OK)?;
        let asset: KnowledgeImageIntakeView =
            serde_json::from_slice(&read_bounded(response).await?).map_err(|_| contract_error())?;
        if asset.media_type != "image/png"
            || asset.size_bytes <= 0
            || asset.sha256.len() != 64
            || !asset.sha256.bytes().all(|b| b.is_ascii_hexdigit())
        {
            return Err(contract_error());
        }
        Ok(asset)
    }
}

async fn save_verified_response(
    mut response: Response,
    info: &KnowledgeDownloadView,
    destination: PathBuf,
) -> Result<(), KnowledgeCommandError> {
    use sha2::{Digest, Sha256};
    use tokio::io::AsyncWriteExt;

    let fail = || KnowledgeCommandError::for_category(KnowledgeErrorCategory::SaveFailed);
    if response.content_length() != u64::try_from(info.size_bytes).ok()
        || response
            .headers()
            .get(reqwest::header::CONTENT_TYPE)
            .and_then(|value| value.to_str().ok())
            .map(|value| value.split(';').next().unwrap_or_default())
            != Some(info.media_type.as_str())
    {
        return Err(contract_error());
    }
    let parent = destination.parent().ok_or_else(fail)?.to_owned();
    // A private temporary file in the chosen directory keeps an existing target
    // intact until complete byte count and SHA verification, including cancellation.
    let temporary =
        tauri::async_runtime::spawn_blocking(move || tempfile::NamedTempFile::new_in(parent))
            .await
            .map_err(|_| fail())?
            .map_err(|_| fail())?;
    let mut output = tokio::fs::File::from_std(temporary.reopen().map_err(|_| fail())?);
    let mut digest = Sha256::new();
    let mut size = 0u64;
    while let Some(chunk) = response.chunk().await.map_err(|_| fail())? {
        size = size.checked_add(chunk.len() as u64).ok_or_else(fail)?;
        if size > info.size_bytes as u64 {
            return Err(contract_error());
        }
        digest.update(&chunk);
        output.write_all(&chunk).await.map_err(|_| fail())?;
    }
    let checksum = digest
        .finalize()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect::<String>();
    if size != info.size_bytes as u64 || checksum != info.sha256 {
        return Err(contract_error());
    }
    output.sync_all().await.map_err(|_| fail())?;
    drop(output);
    tauri::async_runtime::spawn_blocking(move || temporary.persist(destination))
        .await
        .map_err(|_| fail())?
        .map_err(|_| fail())?;
    Ok(())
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
        replace_document_id: Option<Uuid>,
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
                            ordinal: ordinal as i64,
                            selected_path: selected_path.to_string(),
                        })
                        .ok_or_else(|| {
                            KnowledgeCommandError::for_category(
                                KnowledgeErrorCategory::SelectionRejected,
                            )
                        })
                })
                .collect::<Result<Vec<_>, _>>()?;
            let (operation, request) = if let Some(document_id) = replace_document_id {
                (
                    "document-intakes",
                    serde_json::to_value(VersionedLocalFileIngestionRequest {
                        idempotency_key,
                        files,
                        replace_document_id: Some(document_id),
                    }),
                )
            } else {
                (
                    "ingestions",
                    serde_json::to_value(IntakeRequest {
                        idempotency_key,
                        files,
                    }),
                )
            };
            let request = request.map_err(|_| contract_error())?;
            let url = format!(
                "{endpoint}/api/internal/v1/knowledge-bases/{knowledge_base_id}/{operation}"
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

    #[tokio::test]
    async fn save_verifies_original_before_replacing_selected_target() {
        use super::{save_verified_response, KnowledgeDownloadView};
        use sha2::{Digest, Sha256};
        let directory = tempfile::tempdir().expect("test directory");
        let destination = directory.path().join("selected.pdf");
        std::fs::write(&destination, b"existing original").expect("existing target");
        let bytes = b"%PDF-synthetic original bytes";
        let checksum = Sha256::digest(bytes)
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        let info = KnowledgeDownloadView {
            asset_id: uuid::Uuid::new_v4(),
            version_id: uuid::Uuid::new_v4(),
            filename: "selected.pdf".into(),
            media_type: "application/pdf".into(),
            size_bytes: bytes.len() as i64,
            sha256: checksum,
        };
        let mut raw = format!("HTTP/1.1 200 OK\r\nContent-Type: application/pdf\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", bytes.len()).into_bytes();
        raw.extend_from_slice(bytes);
        let mut invalid = info.clone();
        invalid.sha256 = "0".repeat(64);
        assert!(save_verified_response(
            response_for(raw.clone()).await,
            &invalid,
            destination.clone()
        )
        .await
        .is_err());
        assert_eq!(
            std::fs::read(&destination).expect("preserved target"),
            b"existing original"
        );
        assert_eq!(
            std::fs::read_dir(directory.path())
                .expect("directory")
                .count(),
            1
        );
        save_verified_response(response_for(raw).await, &info, destination.clone())
            .await
            .expect("verified save");
        assert_eq!(std::fs::read(destination).expect("saved original"), bytes);
        assert_eq!(
            std::fs::read_dir(directory.path())
                .expect("directory")
                .count(),
            1
        );
    }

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
    async fn interrupted_save_preserves_existing_target_and_cleans_partial() {
        use super::{save_verified_response, KnowledgeDownloadView};
        let directory = tempfile::tempdir().unwrap();
        let destination = directory.path().join("existing.pdf");
        std::fs::write(&destination, b"original").unwrap();
        let info = KnowledgeDownloadView {
            asset_id: uuid::Uuid::new_v4(),
            version_id: uuid::Uuid::new_v4(),
            filename: "existing.pdf".into(),
            media_type: "application/pdf".into(),
            size_bytes: 100,
            sha256: "0".repeat(64),
        };
        let truncated =
            b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\nConnection: close\r\n\r\nshort".to_vec();
        assert!(
            save_verified_response(response_for(truncated).await, &info, destination.clone())
                .await
                .is_err()
        );
        assert_eq!(std::fs::read(destination).unwrap(), b"original");
        assert_eq!(std::fs::read_dir(directory.path()).unwrap().count(), 1);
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
