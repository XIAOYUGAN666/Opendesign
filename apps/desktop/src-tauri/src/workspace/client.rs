use std::{future::Future, path::PathBuf, pin::Pin, time::Duration};

use reqwest::{redirect::Policy, Client, StatusCode};
use serde::Serialize;

use super::{WorkspaceErrorCategory, WorkspaceFolderIntentSummary, WorkspacePublicError};
use crate::backend::api::TauriInternalApiToken;

const CONNECT_TIMEOUT: Duration = Duration::from_secs(2);
const REQUEST_TIMEOUT: Duration = Duration::from_secs(5);
const MAX_RESPONSE_BYTES: u64 = 64 * 1024;

pub(crate) trait WorkspaceIntentClient: Send + Sync + 'static {
    fn create_intent(
        &self,
        endpoint: &str,
        internal_token: TauriInternalApiToken,
        selected_path: PathBuf,
    ) -> Pin<
        Box<
            dyn Future<Output = Result<WorkspaceFolderIntentSummary, WorkspacePublicError>>
                + Send
                + '_,
        >,
    >;
}

pub(crate) struct LocalWorkspaceIntentClient {
    client: Client,
}

impl LocalWorkspaceIntentClient {
    pub(crate) async fn display(
        &self,
        endpoint: &str,
        token: TauriInternalApiToken,
        workspace_id: uuid::Uuid,
    ) -> Result<super::WorkspaceDisplay, WorkspacePublicError> {
        let failure = || WorkspacePublicError::for_category(WorkspaceErrorCategory::ApiUnavailable);
        let mut response = self
            .client
            .get(format!(
                "{endpoint}/api/internal/v1/workspaces/{workspace_id}/workspace-display"
            ))
            .bearer_auth(token.secret())
            .send()
            .await
            .map_err(|_| failure())?;
        if response.status() != StatusCode::OK {
            return Err(failure());
        }
        let mut bytes = Vec::new();
        while let Some(chunk) = response.chunk().await.map_err(|_| failure())? {
            if bytes.len() + chunk.len() > 256 * 1024 {
                return Err(WorkspacePublicError::for_category(
                    WorkspaceErrorCategory::ContractViolation,
                ));
            }
            bytes.extend_from_slice(&chunk);
        }
        let display: super::WorkspaceDisplay = serde_json::from_slice(&bytes).map_err(|_| {
            WorkspacePublicError::for_category(WorkspaceErrorCategory::ContractViolation)
        })?;
        display.validate(workspace_id)?;
        Ok(display)
    }

    pub(crate) fn new() -> Result<Self, WorkspacePublicError> {
        Client::builder()
            // The API server is a Tauri-owned loopback service, not external traffic.
            .no_proxy()
            .redirect(Policy::none())
            .connect_timeout(CONNECT_TIMEOUT)
            .timeout(REQUEST_TIMEOUT)
            .build()
            .map(|client| Self { client })
            .map_err(|_| WorkspacePublicError::for_category(WorkspaceErrorCategory::ApiUnavailable))
    }
}

impl WorkspaceIntentClient for LocalWorkspaceIntentClient {
    fn create_intent(
        &self,
        endpoint: &str,
        internal_token: TauriInternalApiToken,
        selected_path: PathBuf,
    ) -> Pin<
        Box<
            dyn Future<Output = Result<WorkspaceFolderIntentSummary, WorkspacePublicError>>
                + Send
                + '_,
        >,
    > {
        let endpoint = endpoint.to_string();
        Box::pin(async move {
            #[derive(Serialize)]
            #[serde(rename_all = "camelCase")]
            struct IntentRequest {
                selected_path: String,
            }

            let response = self
                .client
                .post(format!(
                    "{endpoint}/api/internal/v1/workspace-folder-intents"
                ))
                .bearer_auth(internal_token.secret())
                .json(&IntentRequest {
                    selected_path: selected_path.to_string_lossy().into_owned(),
                })
                .send()
                .await
                .map_err(|error| {
                    WorkspacePublicError::for_category(if error.is_timeout() {
                        WorkspaceErrorCategory::RequestTimeout
                    } else {
                        WorkspaceErrorCategory::ApiUnavailable
                    })
                })?;
            if response.status() != StatusCode::CREATED {
                let category = match response.status() {
                    StatusCode::UNAUTHORIZED
                    | StatusCode::FORBIDDEN
                    | StatusCode::CONFLICT
                    | StatusCode::UNPROCESSABLE_ENTITY => WorkspaceErrorCategory::IntentRejected,
                    StatusCode::INTERNAL_SERVER_ERROR
                    | StatusCode::BAD_GATEWAY
                    | StatusCode::SERVICE_UNAVAILABLE
                    | StatusCode::GATEWAY_TIMEOUT => WorkspaceErrorCategory::ApiUnavailable,
                    _ => WorkspaceErrorCategory::ContractViolation,
                };
                return Err(WorkspacePublicError::for_category(category));
            }
            if response
                .content_length()
                .is_some_and(|length| length > MAX_RESPONSE_BYTES)
            {
                return Err(WorkspacePublicError::for_category(
                    WorkspaceErrorCategory::ContractViolation,
                ));
            }
            let body = response.bytes().await.map_err(|_| {
                WorkspacePublicError::for_category(WorkspaceErrorCategory::ContractViolation)
            })?;
            if body.len() as u64 > MAX_RESPONSE_BYTES {
                return Err(WorkspacePublicError::for_category(
                    WorkspaceErrorCategory::ContractViolation,
                ));
            }
            serde_json::from_slice(&body).map_err(|_| {
                WorkspacePublicError::for_category(WorkspaceErrorCategory::ContractViolation)
            })
        })
    }
}
