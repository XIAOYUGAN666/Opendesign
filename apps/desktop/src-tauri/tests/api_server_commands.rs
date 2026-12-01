use desktop_core::backend::api::{
    ApiServerErrorCategory, ApiServerLifecycleSnapshot, ApiServerPublicError,
};
use serde_json::json;

#[test]
fn api_server_public_values_use_only_safe_camel_case_fields() {
    assert_eq!(
        serde_json::to_value(ApiServerLifecycleSnapshot::Stopped).expect("serialize stopped"),
        json!({ "phase": "stopped" })
    );

    let value = serde_json::to_value(ApiServerPublicError::for_category(
        ApiServerErrorCategory::ReadinessTimeout,
    ))
    .expect("serialize error");
    assert_eq!(value.as_object().expect("error object").len(), 2);
    assert_eq!(value["retryable"], true);
}
