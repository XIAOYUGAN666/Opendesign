use uuid::Uuid;

use super::{
    client::{KnowledgeIntakeClient, LocalKnowledgeIntakeClient},
    dialog::{KnowledgeFileDialog, NativeKnowledgeFileDialog},
    KnowledgeCommandError, KnowledgeErrorCategory, KnowledgeFileIntakeOutcome,
};
use crate::backend::api::{ApiServerLifecycleSnapshot, ApiServerLifecycleState};

#[tauri::command]
pub async fn save_knowledge_document(
    knowledge_base_id: String,
    document_id: String,
    version_id: String,
    app: tauri::AppHandle,
    api_server: tauri::State<'_, ApiServerLifecycleState>,
) -> Result<super::types::KnowledgeSaveOutcome, KnowledgeCommandError> {
    let base = Uuid::parse_str(&knowledge_base_id).map_err(|_| invalid_request())?;
    let document = Uuid::parse_str(&document_id).map_err(|_| invalid_request())?;
    let version = Uuid::parse_str(&version_id).map_err(|_| invalid_request())?;
    let connection = match api_server.snapshot().await {
        ApiServerLifecycleSnapshot::Ready { connection } => connection,
        _ => {
            return Err(KnowledgeCommandError::for_category(
                KnowledgeErrorCategory::ApiUnavailable,
            ))
        }
    };
    let client = LocalKnowledgeIntakeClient::new()?;
    let info = client
        .download_info(
            connection.endpoint(),
            connection.public_access_token.clone(),
            base,
            document,
            version,
        )
        .await?;
    let dialog = NativeKnowledgeFileDialog::new(app);
    let Some(mut paths) = dialog.save_file(info.filename.clone()).await? else {
        return Ok(super::types::KnowledgeSaveOutcome::Cancelled);
    };
    let destination = paths.pop().ok_or_else(invalid_request)?;
    client
        .save_original(
            connection.endpoint(),
            connection.public_access_token.clone(),
            base,
            document,
            &info,
            destination,
        )
        .await?;
    Ok(super::types::KnowledgeSaveOutcome::Saved)
}

#[tauri::command]
pub async fn pick_knowledge_chunk_image(
    knowledge_base_id: String,
    document_id: String,
    idempotency_key: String,
    app: tauri::AppHandle,
    api_server: tauri::State<'_, ApiServerLifecycleState>,
) -> Result<super::types::KnowledgeImageOutcome, KnowledgeCommandError> {
    let base = Uuid::parse_str(&knowledge_base_id).map_err(|_| invalid_request())?;
    let document = Uuid::parse_str(&document_id).map_err(|_| invalid_request())?;
    let key = Uuid::parse_str(&idempotency_key).map_err(|_| invalid_request())?;
    let connection = match api_server.snapshot().await {
        ApiServerLifecycleSnapshot::Ready { connection } => connection,
        _ => {
            return Err(KnowledgeCommandError::for_category(
                KnowledgeErrorCategory::ApiUnavailable,
            ))
        }
    };
    let dialog = NativeKnowledgeFileDialog::new(app);
    let Some(mut paths) = dialog
        .pick_files(vec![
            "png".into(),
            "jpg".into(),
            "jpeg".into(),
            "webp".into(),
        ])
        .await?
    else {
        return Ok(super::types::KnowledgeImageOutcome::Cancelled);
    };
    if paths.len() != 1 {
        return Err(KnowledgeCommandError::for_category(
            KnowledgeErrorCategory::SelectionRejected,
        ));
    }
    let path = paths.pop().ok_or_else(invalid_request)?;
    let token = api_server
        .internal_access_token()
        .map_err(|_| KnowledgeCommandError::for_category(KnowledgeErrorCategory::ApiUnavailable))?;
    let asset = LocalKnowledgeIntakeClient::new()?
        .submit_image(connection.endpoint(), token, base, document, key, path)
        .await?;
    Ok(super::types::KnowledgeImageOutcome::Accepted { asset })
}

#[tauri::command]
pub async fn pick_knowledge_files(
    knowledge_base_id: String,
    idempotency_key: String,
    replace_document_id: Option<Uuid>,
    app: tauri::AppHandle,
    api_server: tauri::State<'_, ApiServerLifecycleState>,
) -> Result<KnowledgeFileIntakeOutcome, KnowledgeCommandError> {
    let dialog = NativeKnowledgeFileDialog::new(app);
    let client = LocalKnowledgeIntakeClient::new()?;
    pick_with_ports(
        &knowledge_base_id,
        &idempotency_key,
        replace_document_id,
        &dialog,
        &client,
        &api_server,
    )
    .await
}

async fn pick_with_ports(
    knowledge_base_id: &str,
    idempotency_key: &str,
    replace_document_id: Option<Uuid>,
    dialog: &dyn KnowledgeFileDialog,
    client: &dyn KnowledgeIntakeClient,
    api_server: &ApiServerLifecycleState,
) -> Result<KnowledgeFileIntakeOutcome, KnowledgeCommandError> {
    let knowledge_base_id = Uuid::parse_str(knowledge_base_id).map_err(|_| invalid_request())?;
    let idempotency_key = Uuid::parse_str(idempotency_key).map_err(|_| invalid_request())?;
    let connection = match api_server.snapshot().await {
        ApiServerLifecycleSnapshot::Ready { connection } => connection,
        _ => {
            return Err(KnowledgeCommandError::for_category(
                KnowledgeErrorCategory::ApiUnavailable,
            ));
        }
    };
    let policy = client
        .fetch_policy(
            connection.endpoint(),
            connection.public_access_token.clone(),
        )
        .await?;
    let extensions = policy
        .dialog_extensions()
        .into_iter()
        .map(str::to_string)
        .collect();
    let Some(selected_paths) = validate_selection(&policy, dialog.pick_files(extensions).await?)?
    else {
        return Ok(KnowledgeFileIntakeOutcome::Cancelled);
    };
    if replace_document_id.is_some() && selected_paths.len() != 1 {
        return Err(KnowledgeCommandError::for_category(
            KnowledgeErrorCategory::SelectionRejected,
        ));
    }
    let internal_token = api_server
        .internal_access_token()
        .map_err(|_| KnowledgeCommandError::for_category(KnowledgeErrorCategory::ApiUnavailable))?;
    let ingestions = client
        .submit_files(
            connection.endpoint(),
            internal_token,
            knowledge_base_id,
            idempotency_key,
            selected_paths,
            replace_document_id,
        )
        .await?;
    Ok(KnowledgeFileIntakeOutcome::Accepted { ingestions })
}

fn invalid_request() -> KnowledgeCommandError {
    KnowledgeCommandError::for_category(KnowledgeErrorCategory::InvalidRequest)
}

fn validate_selection(
    policy: &super::types::KnowledgeIngestionPolicy,
    selected: Option<Vec<std::path::PathBuf>>,
) -> Result<Option<Vec<std::path::PathBuf>>, KnowledgeCommandError> {
    let Some(paths) = selected.filter(|paths| !paths.is_empty()) else {
        return Ok(None);
    };
    if paths.len() > usize::try_from(policy.max_files_per_selection).unwrap_or(0)
        || paths.iter().any(|path| !policy.accepts_path(path))
    {
        return Err(KnowledgeCommandError::for_category(
            KnowledgeErrorCategory::SelectionRejected,
        ));
    }
    Ok(Some(paths))
}

#[cfg(test)]
mod tests {
    use std::{future::Future, path::PathBuf, pin::Pin};

    use super::{pick_with_ports, validate_selection};
    use crate::{
        backend::api::{ApiServerLifecycleState, PublicApiAccessToken, TauriInternalApiToken},
        knowledge::{
            client::KnowledgeIntakeClient,
            dialog::{KnowledgeDialogFuture, KnowledgeFileDialog},
            types::KnowledgeIngestionPolicy,
            KnowledgeCommandError, KnowledgeErrorCategory, KnowledgeIngestionView,
        },
    };

    fn policy() -> KnowledgeIngestionPolicy {
        serde_json::from_value(serde_json::json!({
            "formats": [{
                "extension": ".pdf",
                "mimeType": "application/pdf",
                "parserRoute": "vlm",
                "nativeLocationKind": "page",
                "visualCapability": "page_and_region"
            }],
            "maxFilesPerSelection": 20,
            "maxLocalSourceBytes": 1,
            "providerSubmissionBytes": 1,
            "providerSubmissionPages": 1,
            "pdfAutoSegmentation": true
        }))
        .expect("valid fixture policy")
    }

    struct PanicDialog;

    impl KnowledgeFileDialog for PanicDialog {
        fn pick_files(&self, _extensions: Vec<String>) -> KnowledgeDialogFuture<'_> {
            Box::pin(async { panic!("dialog must not open") })
        }
    }

    struct PanicClient;

    impl KnowledgeIntakeClient for PanicClient {
        fn fetch_policy(
            &self,
            _endpoint: &str,
            _public_token: PublicApiAccessToken,
        ) -> Pin<
            Box<
                dyn Future<Output = Result<KnowledgeIngestionPolicy, KnowledgeCommandError>>
                    + Send
                    + '_,
            >,
        > {
            Box::pin(async { panic!("policy must not be fetched") })
        }

        fn submit_files(
            &self,
            _endpoint: &str,
            _internal_token: TauriInternalApiToken,
            _knowledge_base_id: uuid::Uuid,
            _idempotency_key: uuid::Uuid,
            _selected_paths: Vec<PathBuf>,
            _replace_document_id: Option<uuid::Uuid>,
        ) -> Pin<
            Box<
                dyn Future<Output = Result<Vec<KnowledgeIngestionView>, KnowledgeCommandError>>
                    + Send
                    + '_,
            >,
        > {
            Box::pin(async { panic!("intake must not be submitted") })
        }
    }

    #[test]
    fn selection_accepts_one_and_twenty_files_but_rejects_twenty_one() {
        let one = vec![PathBuf::from("one.pdf")];
        assert_eq!(
            validate_selection(&policy(), Some(one.clone())).expect("one file"),
            Some(one)
        );
        let twenty = (0..20)
            .map(|index| PathBuf::from(format!("{index}.PDF")))
            .collect::<Vec<_>>();
        assert_eq!(
            validate_selection(&policy(), Some(twenty.clone())).expect("twenty files"),
            Some(twenty)
        );
        let twenty_one = (0..21)
            .map(|index| PathBuf::from(format!("{index}.pdf")))
            .collect::<Vec<_>>();
        assert_eq!(
            validate_selection(&policy(), Some(twenty_one))
                .expect_err("twenty-one files rejected")
                .category,
            KnowledgeErrorCategory::SelectionRejected
        );
    }

    #[test]
    fn selection_treats_cancel_as_cancel_and_rejects_an_unlisted_extension() {
        assert_eq!(validate_selection(&policy(), None).expect("cancel"), None);
        assert_eq!(
            validate_selection(&policy(), Some(Vec::new())).expect("empty cancel"),
            None
        );
        assert_eq!(
            validate_selection(&policy(), Some(vec![PathBuf::from("secret.exe")]))
                .expect_err("wrong extension")
                .category,
            KnowledgeErrorCategory::SelectionRejected
        );
    }

    #[tokio::test]
    async fn malformed_ids_and_an_unready_api_fail_before_opening_the_dialog() {
        let api = ApiServerLifecycleState::new();
        let malformed = pick_with_ports(
            "not-a-uuid",
            "also-bad",
            None,
            &PanicDialog,
            &PanicClient,
            &api,
        )
        .await
        .expect_err("malformed IDs rejected");
        assert_eq!(malformed.category, KnowledgeErrorCategory::InvalidRequest);

        let unready = pick_with_ports(
            &uuid::Uuid::new_v4().to_string(),
            &uuid::Uuid::new_v4().to_string(),
            None,
            &PanicDialog,
            &PanicClient,
            &api,
        )
        .await
        .expect_err("unready API rejected");
        assert_eq!(unready.category, KnowledgeErrorCategory::ApiUnavailable);
        assert!(unready.retryable);
    }
}
