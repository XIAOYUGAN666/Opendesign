use desktop_core::knowledge::{
    KnowledgeCommandError, KnowledgeErrorCategory, KnowledgeFileIntakeOutcome,
    KnowledgeIngestionStage, KnowledgeIngestionView, KnowledgeSourceKind,
};

fn sample_ingestion() -> KnowledgeIngestionView {
    KnowledgeIngestionView {
        id: uuid::Uuid::nil(),
        knowledge_base_id: uuid::Uuid::nil(),
        document_id: None,
        source_kind: KnowledgeSourceKind::LocalFile,
        display_name: "beam-design.pdf".to_string(),
        stage: KnowledgeIngestionStage::Accepted,
        progress: 0,
        attempt: 1,
        segment_count: None,
        confirmation_required: false,
        error_category: None,
        created_at: "2026-09-13T00:00:00Z".to_string(),
        updated_at: "2026-09-13T00:00:00Z".to_string(),
    }
}

#[test]
fn cancelled_and_accepted_outcomes_have_a_narrow_path_free_shape() {
    assert_eq!(
        serde_json::to_value(KnowledgeFileIntakeOutcome::Cancelled).expect("serialize cancel"),
        serde_json::json!({ "outcome": "cancelled" })
    );

    let value = serde_json::to_value(KnowledgeFileIntakeOutcome::Accepted {
        ingestions: vec![sample_ingestion()],
    })
    .expect("serialize accepted intake");
    let serialized = value.to_string();
    assert_eq!(value["outcome"], "accepted");
    assert_eq!(value["ingestions"][0]["displayName"], "beam-design.pdf");
    assert!(!serialized.contains("selectedPath"));
    assert!(!serialized.contains("C:\\"));
}

#[test]
fn public_errors_expose_only_category_and_retryability() {
    let error = KnowledgeCommandError::for_category(KnowledgeErrorCategory::ApiUnavailable);
    assert_eq!(
        serde_json::to_value(error).expect("serialize error"),
        serde_json::json!({
            "category": "apiUnavailable",
            "retryable": true
        })
    );
}
