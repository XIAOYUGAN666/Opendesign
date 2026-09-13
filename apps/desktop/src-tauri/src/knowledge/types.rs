use serde::{Deserialize, Serialize};
use uuid::Uuid;

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(tag = "outcome", rename_all = "camelCase")]
pub enum KnowledgeFileIntakeOutcome {
    Cancelled,
    Accepted {
        ingestions: Vec<KnowledgeIngestionView>,
    },
}

#[derive(Debug, Clone, Copy, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub enum KnowledgeErrorCategory {
    InvalidRequest,
    ApiUnavailable,
    RequestTimeout,
    ContractViolation,
    IntakeRejected,
    SelectionRejected,
    DialogFailure,
}

#[derive(Debug, Clone, Serialize, thiserror::Error, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
#[error("Knowledge file intake failed")]
pub struct KnowledgeCommandError {
    pub category: KnowledgeErrorCategory,
    pub retryable: bool,
}

impl KnowledgeCommandError {
    pub fn for_category(category: KnowledgeErrorCategory) -> Self {
        Self {
            retryable: matches!(
                category,
                KnowledgeErrorCategory::ApiUnavailable | KnowledgeErrorCategory::RequestTimeout
            ),
            category,
        }
    }
}

#[derive(Debug, Clone, Copy, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum KnowledgeSourceKind {
    LocalFile,
    DirectFileUrl,
    WebPage,
}

#[derive(Debug, Clone, Copy, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum KnowledgeIngestionStage {
    Accepted,
    Staged,
    AwaitingConfirmation,
    SourcePrepared,
    MineruSubmitted,
    MineruProcessing,
    ArtifactsSaved,
    Normalized,
    Chunked,
    Embedded,
    QdrantStaged,
    CoverageVerified,
    Published,
    Duplicate,
    ActionRequired,
    RetryableFailed,
    TerminalFailed,
}

#[derive(Debug, Clone, Copy, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum KnowledgeIngestionErrorCategory {
    UnsupportedFileType,
    FileTooLarge,
    FileEmpty,
    FileUnreadable,
    FileChangedDuringCopy,
    SourceExceedsLocalLimit,
    InsufficientStorage,
    DuplicateContent,
    PdfSegmentFailed,
    PdfSinglePageTooLarge,
    OversizeRequiresPdf,
    UrlInvalid,
    UrlNotPublic,
    UrlRedirectRejected,
    UrlDownloadTooLarge,
    WebpageFetchFailed,
    WebpageOutputIncomplete,
    MineruAuthFailed,
    MineruRateLimited,
    MineruUnavailable,
    MineruParseFailed,
    MineruOutputInvalid,
    MineruOutputUnsupported,
    ArtifactIntegrityFailed,
    OpenaiAuthFailed,
    OpenaiRateLimited,
    OpenaiUnavailable,
    OpenrouterAuthFailed,
    OpenrouterRateLimited,
    OpenrouterUnavailable,
    OpenrouterBatchFailed,
    VisualEmbeddingFailed,
    QdrantUnavailable,
    QdrantSchemaMismatch,
    QdrantWriteFailed,
    CoverageIncomplete,
    DeleteIncomplete,
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct KnowledgeIngestionView {
    pub id: Uuid,
    pub knowledge_base_id: Uuid,
    pub document_id: Option<Uuid>,
    pub source_kind: KnowledgeSourceKind,
    pub display_name: String,
    pub stage: KnowledgeIngestionStage,
    pub progress: u8,
    pub attempt: u32,
    pub segment_count: Option<u32>,
    pub confirmation_required: bool,
    pub error_category: Option<KnowledgeIngestionErrorCategory>,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct KnowledgeIngestionPolicy {
    pub accepted_extensions: Vec<String>,
    pub max_files_per_selection: u8,
    pub max_local_source_bytes: u64,
    pub provider_submission_bytes: u64,
    pub provider_submission_pages: u32,
    pub pdf_auto_segmentation: bool,
    pub segment_confirmation_threshold: u32,
}

impl KnowledgeIngestionPolicy {
    pub(crate) fn validate(self) -> Result<Self, KnowledgeCommandError> {
        let valid_extensions = !self.accepted_extensions.is_empty()
            && self.accepted_extensions.len() <= 64
            && self
                .accepted_extensions
                .windows(2)
                .all(|pair| pair[0] < pair[1])
            && self.accepted_extensions.iter().all(|extension| {
                extension.len() >= 2
                    && extension.len() <= 16
                    && extension.starts_with('.')
                    && extension[1..]
                        .bytes()
                        .all(|byte| byte.is_ascii_alphanumeric())
            });
        if !valid_extensions
            || self.max_files_per_selection != 20
            || self.max_local_source_bytes == 0
            || self.provider_submission_bytes == 0
            || self.provider_submission_pages == 0
            || !self.pdf_auto_segmentation
            || self.segment_confirmation_threshold == 0
        {
            return Err(KnowledgeCommandError::for_category(
                KnowledgeErrorCategory::ContractViolation,
            ));
        }
        Ok(self)
    }

    pub(crate) fn dialog_extensions(&self) -> Vec<&str> {
        self.accepted_extensions
            .iter()
            .map(|extension| &extension[1..])
            .collect()
    }

    pub(crate) fn accepts_path(&self, path: &std::path::Path) -> bool {
        path.extension()
            .and_then(|extension| extension.to_str())
            .map(|extension| format!(".{extension}").to_ascii_lowercase())
            .is_some_and(|extension| self.accepted_extensions.binary_search(&extension).is_ok())
    }
}

pub(crate) fn validate_ingestions(
    ingestions: &[KnowledgeIngestionView],
    knowledge_base_id: Uuid,
    expected_count: usize,
) -> Result<(), KnowledgeCommandError> {
    let valid = ingestions.len() == expected_count
        && ingestions.iter().all(|ingestion| {
            ingestion.knowledge_base_id == knowledge_base_id
                && ingestion.source_kind == KnowledgeSourceKind::LocalFile
                && ingestion.progress <= 100
                && ingestion.attempt > 0
                && !ingestion.display_name.is_empty()
                && ingestion.display_name.len() <= 255
                && safe_boundary_string(&ingestion.display_name)
                && safe_boundary_string(&ingestion.created_at)
                && safe_boundary_string(&ingestion.updated_at)
        });
    if valid {
        Ok(())
    } else {
        Err(KnowledgeCommandError::for_category(
            KnowledgeErrorCategory::ContractViolation,
        ))
    }
}

fn safe_boundary_string(value: &str) -> bool {
    !(value.contains(['/', '\\'])
        || value.to_ascii_lowercase().contains("file:")
        || (value.len() >= 3
            && value.as_bytes()[0].is_ascii_alphabetic()
            && value.as_bytes()[1] == b':'))
}

#[cfg(test)]
mod tests {
    use super::KnowledgeIngestionPolicy;
    use crate::knowledge::KnowledgeErrorCategory;

    fn policy_json() -> serde_json::Value {
        serde_json::json!({
            "acceptedExtensions": [".docx", ".pdf"],
            "maxFilesPerSelection": 20,
            "maxLocalSourceBytes": 1,
            "providerSubmissionBytes": 1,
            "providerSubmissionPages": 1,
            "pdfAutoSegmentation": true,
            "segmentConfirmationThreshold": 5
        })
    }

    #[test]
    fn policy_requires_the_exact_server_contract_and_sorted_safe_extensions() {
        serde_json::from_value::<KnowledgeIngestionPolicy>(policy_json())
            .expect("parse policy")
            .validate()
            .expect("valid policy");

        let mut unknown = policy_json();
        unknown["unexpected"] = serde_json::json!(true);
        assert!(serde_json::from_value::<KnowledgeIngestionPolicy>(unknown).is_err());

        let mut wrong_cap = policy_json();
        wrong_cap["maxFilesPerSelection"] = serde_json::json!(21);
        let error = serde_json::from_value::<KnowledgeIngestionPolicy>(wrong_cap)
            .expect("parse wrong-cap policy")
            .validate()
            .expect_err("reject wrong server cap");
        assert_eq!(error.category, KnowledgeErrorCategory::ContractViolation);

        let mut unsafe_extension = policy_json();
        unsafe_extension["acceptedExtensions"] = serde_json::json!(["../pdf"]);
        assert!(
            serde_json::from_value::<KnowledgeIngestionPolicy>(unsafe_extension)
                .expect("parse unsafe extension policy")
                .validate()
                .is_err()
        );
    }
}
