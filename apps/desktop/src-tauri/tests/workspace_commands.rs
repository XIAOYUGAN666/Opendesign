use desktop_core::workspace::{WorkspaceFolderIntentSummary, WorkspaceFolderSelectionOutcome};
use serde_json::json;

#[test]
fn selected_workspace_outcome_serializes_only_the_safe_intent_summary() {
    let outcome = WorkspaceFolderSelectionOutcome::Selected {
        intent: WorkspaceFolderIntentSummary {
            id: "intent-123".to_string(),
            display_name: "bridge-study".to_string(),
            display_path: "…/bridge-study".to_string(),
            expires_at: "2026-09-09T12:00:00Z".to_string(),
        },
    };

    let value = serde_json::to_value(outcome).expect("serialize outcome");
    assert_eq!(
        value,
        json!({
            "outcome": "selected",
            "intent": {
                "id": "intent-123",
                "displayName": "bridge-study",
                "displayPath": "…/bridge-study",
                "expiresAt": "2026-09-09T12:00:00Z"
            }
        })
    );
    assert!(!value.to_string().contains("selectedPath"));
}
