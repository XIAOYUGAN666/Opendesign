use desktop_core::permission_profile::{
    ApplicationPermissionProfile, ApplicationPermissionProfileSnapshot, PermissionProfile,
    PermissionProfilePublicError, PermissionProfileTransition, PermissionProfileTransitionState,
};
use serde_json::json;

#[test]
fn permission_profile_dtos_use_the_frozen_camel_case_contract() {
    let snapshot = ApplicationPermissionProfileSnapshot {
        record: ApplicationPermissionProfile {
            profile: PermissionProfile::AutoReview,
            revision: 2,
            schema_version: 1,
            updated_at: "2026-09-11T00:00:00Z".to_string(),
        },
        transition: PermissionProfileTransition {
            schema_version: 1,
            state: PermissionProfileTransitionState::Ready,
            target_profile: None,
            error_category: None,
        },
    };

    assert_eq!(
        serde_json::to_value(snapshot).expect("serialize permission profile"),
        json!({
            "record": {
                "profile": "auto_review",
                "revision": 2,
                "schemaVersion": 1,
                "updatedAt": "2026-09-11T00:00:00Z"
            },
            "transition": {
                "schemaVersion": 1,
                "state": "ready",
                "targetProfile": null,
                "errorCategory": null
            }
        })
    );
}

#[test]
fn permission_profile_errors_expose_only_a_safe_category_and_retryability() {
    let error = PermissionProfilePublicError::unavailable(true);
    let value = serde_json::to_value(error).expect("serialize public error");

    assert_eq!(
        value,
        json!({
            "category": "PERMISSION_PROFILE_UNAVAILABLE",
            "retryable": true
        })
    );
}
