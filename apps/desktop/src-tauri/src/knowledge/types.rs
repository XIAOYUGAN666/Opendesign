use serde::Serialize;
use uuid::Uuid;

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(tag = "outcome", rename_all = "camelCase")]
pub enum KnowledgeFileIntakeOutcome {
    Cancelled,
    Accepted {
        ingestions: Vec<KnowledgeIngestionView>,
    },
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(tag = "outcome", rename_all = "camelCase")]
pub enum KnowledgeSaveOutcome {
    Cancelled,
    Saved,
}

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(tag = "outcome", rename_all = "camelCase")]
pub enum KnowledgeImageOutcome {
    Cancelled,
    Accepted {
        asset: super::api_contract_generated::KnowledgeImageIntakeView,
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
    SaveFailed,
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

pub(crate) use super::api_contract_generated::KnowledgeIngestionPolicyView as KnowledgeIngestionPolicy;
pub use super::api_contract_generated::{
    IngestionStage as KnowledgeIngestionStage,
    KnowledgeErrorCategory as KnowledgeIngestionErrorCategory, KnowledgeIngestionView,
    SourceKind as KnowledgeSourceKind,
};

impl KnowledgeIngestionPolicy {
    pub(crate) fn validate(self) -> Result<Self, KnowledgeCommandError> {
        let valid_extensions = !self.formats.is_empty()
            && self.formats.len() <= 64
            && self
                .formats
                .windows(2)
                .all(|pair| pair[0].extension < pair[1].extension)
            && self.formats.iter().all(|format| {
                let extension = &format.extension;
                extension.len() >= 2
                    && extension.len() <= 16
                    && extension.starts_with('.')
                    && extension[1..]
                        .bytes()
                        .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit())
            });
        if !valid_extensions
            || self.max_files_per_selection != 20
            || self.max_local_source_bytes <= 0
            || self.provider_submission_bytes <= 0
            || self.provider_submission_pages <= 0
            || !self.pdf_auto_segmentation
        {
            return Err(KnowledgeCommandError::for_category(
                KnowledgeErrorCategory::ContractViolation,
            ));
        }
        Ok(self)
    }

    pub(crate) fn dialog_extensions(&self) -> Vec<&str> {
        self.formats
            .iter()
            .map(|format| &format.extension[1..])
            .collect()
    }

    pub(crate) fn accepts_path(&self, path: &std::path::Path) -> bool {
        path.extension()
            .and_then(|extension| extension.to_str())
            .map(|extension| format!(".{extension}").to_ascii_lowercase())
            .is_some_and(|extension| {
                self.formats
                    .binary_search_by(|format| format.extension.cmp(&extension))
                    .is_ok()
            })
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
                && (0..=100).contains(&ingestion.progress)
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
        unsafe_extension["formats"][0]["extension"] = serde_json::json!("../pdf");
        assert!(
            serde_json::from_value::<KnowledgeIngestionPolicy>(unsafe_extension)
                .expect("parse unsafe extension policy")
                .validate()
                .is_err()
        );
    }
}
