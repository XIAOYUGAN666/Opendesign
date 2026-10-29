use super::connector_control::{
    decode_connection_event, decode_control_frame, ConnectionBindingV1, ConnectorControlCommandV1,
    ConnectorWireContractV1,
};

fn binding() -> serde_json::Value {
    serde_json::json!({
        "packageId": "fixture-engineering",
        "releaseDigest": format!("sha256:{}", "a".repeat(64)),
        "connectorInstanceId": format!("ci_{}", "b".repeat(32)),
        "generation": 1,
        "configurationRevision": 1,
        "secretRevision": 0
    })
}

#[test]
fn connection_events_require_current_identity_and_safe_fixed_fields() {
    let event = serde_json::json!({
        "kind": "connectionCheckCompleted", "schemaVersion": 1,
        "operationId": "c5ee5294-a247-4eea-a4a8-a1413d7db05a",
        "binding": binding(), "sequence": 1, "outcome": "confirmed",
        "reason": "none", "softwareInstanceId": "si_fixture"
    });
    let expected: ConnectionBindingV1 = serde_json::from_value(binding()).unwrap();
    assert!(decode_connection_event(&serde_json::to_vec(&event).unwrap(), &expected).is_ok());
    let mut missing_instance = event.clone();
    missing_instance
        .as_object_mut()
        .unwrap()
        .remove("softwareInstanceId");
    assert!(
        decode_connection_event(&serde_json::to_vec(&missing_instance).unwrap(), &expected)
            .is_err()
    );
    let mut stale = expected.clone();
    stale.generation += 1;
    assert!(decode_connection_event(&serde_json::to_vec(&event).unwrap(), &stale).is_err());
    let mut unsafe_event = event.clone();
    unsafe_event["detail"] = "arbitrary software error".into();
    assert!(
        decode_connection_event(&serde_json::to_vec(&unsafe_event).unwrap(), &expected).is_err()
    );
    unsafe_event = event;
    unsafe_event["sequence"] = 0.into();
    assert!(
        decode_connection_event(&serde_json::to_vec(&unsafe_event).unwrap(), &expected).is_err()
    );
    unsafe_event["sequence"] = 1.into();
    unsafe_event["reason"] = "credentialMissing".into();
    assert!(
        decode_connection_event(&serde_json::to_vec(&unsafe_event).unwrap(), &expected).is_err()
    );
}

fn ensure() -> serde_json::Value {
    serde_json::json!({
        "schemaVersion": 1,
        "kind": "ensureSoftwareConnection",
        "operationId": "c5ee5294-a247-4eea-a4a8-a1413d7db05a",
        "cause": "manual",
        "binding": binding(),
        "deadlineMs": 15000
    })
}

#[test]
fn fixed_connection_command_is_bounded_and_identity_scoped() {
    let frame = serde_json::to_vec(&ensure()).unwrap();
    let command = decode_control_frame(&frame).expect("valid command");
    let expected: ConnectionBindingV1 = serde_json::from_value(binding()).unwrap();
    assert!(command.matches_binding(&expected));
    let mut replacement = binding();
    replacement["generation"] = 2.into();
    let replacement: ConnectionBindingV1 = serde_json::from_value(replacement).unwrap();
    assert!(!command.matches_binding(&replacement));
    assert!(matches!(
        command,
        ConnectorControlCommandV1::EnsureSoftwareConnection { .. }
    ));
}

#[test]
fn native_peer_update_is_private_and_identity_bound() {
    let peer = serde_json::json!({"host":"127.0.0.1","port":12345,"token":"s".repeat(40),"generation":1,"connectorBuildId":format!("sha256:{}","c".repeat(64)),"contractDigest":format!("sha256:{}","d".repeat(64)),"softwareInstanceId":"si_fixture"});
    let value = serde_json::json!({"kind":"nativePeerChanged","schemaVersion":1,"binding":binding(),"peerRevision":1,"peer":peer});
    let decoded = decode_control_frame(&serde_json::to_vec(&value).unwrap()).unwrap();
    assert!(!format!("{decoded:?}").contains(&"s".repeat(40)));
    let expected: ConnectionBindingV1 = serde_json::from_value(binding()).unwrap();
    assert!(decoded.matches_binding(&expected));
}

#[test]
fn malformed_or_unbounded_control_frames_are_rejected() {
    let mut invalid = ensure();
    invalid["deadlineMs"] = 15001.into();
    assert!(decode_control_frame(&serde_json::to_vec(&invalid).unwrap()).is_err());
    invalid = ensure();
    invalid["credential"] = "must-not-be-a-control-field".into();
    assert!(decode_control_frame(&serde_json::to_vec(&invalid).unwrap()).is_err());
    assert!(decode_control_frame(&vec![b' '; 16 * 1024 + 1]).is_err());
    let duplicate = String::from_utf8(serde_json::to_vec(&ensure()).unwrap())
        .unwrap()
        .replacen(
            "\"schemaVersion\":1",
            "\"schemaVersion\":1,\"schemaVersion\":1",
            1,
        );
    assert!(decode_control_frame(duplicate.as_bytes()).is_err());
}

#[test]
fn exported_schema_contains_connection_identity_and_deadline_bounds() {
    let schema = serde_json::to_value(schemars::schema_for!(ConnectorControlCommandV1)).unwrap();
    let definitions = &schema["$defs"]["ConnectionBindingV1"]["properties"];
    assert_eq!(definitions["generation"]["minimum"], 1);
    assert_eq!(
        definitions["generation"]["maximum"],
        9_007_199_254_740_991_u64
    );
    assert_eq!(
        definitions["releaseDigest"]["pattern"],
        "^sha256:[a-f0-9]{64}$"
    );
    let variants = schema["oneOf"].as_array().unwrap();
    let ensure = variants
        .iter()
        .find(|variant| variant["properties"]["kind"]["const"] == "ensureSoftwareConnection")
        .unwrap();
    assert_eq!(ensure["properties"]["deadlineMs"]["maximum"], 15_000);
    assert_eq!(ensure["properties"]["schemaVersion"]["minimum"], 1);
}

#[test]
fn exported_wire_schema_includes_commands_and_connection_events() {
    let schema = serde_json::to_value(schemars::schema_for!(ConnectorWireContractV1)).unwrap();
    let definitions = schema["$defs"].as_object().unwrap();
    assert!(definitions.contains_key("ConnectorControlCommandV1"));
    assert!(definitions.contains_key("ConnectorEventV1"));
}

#[test]
fn software_connection_view_exposes_only_safe_state() {
    use super::connector_control::ConnectionReasonV1;
    use super::types::{
        ConnectionRetryDispositionV1, SoftwareConnectionStateV1, SoftwareConnectionViewV1,
    };
    let view = SoftwareConnectionViewV1 {
        state: SoftwareConnectionStateV1::Unconfirmed,
        reason: ConnectionReasonV1::Timeout,
        retry_disposition: ConnectionRetryDispositionV1::Automatic,
        last_checked_at: Some(10),
        last_verified_at: None,
    };
    let value = serde_json::to_value(view).unwrap();
    assert_eq!(value["state"], "unconfirmed");
    assert_eq!(value["retryDisposition"], "automatic");
    assert!(value.get("credential").is_none());
    assert!(value.get("path").is_none());
}

#[test]
fn bootstrap_accepts_missing_software_and_credentials_without_exposing_them_in_connection_commands()
{
    use super::connector_control::decode_bootstrap_frame;
    let value = serde_json::json!({"schemaVersion":3,"binding":binding(),"mode":"runtime","bind":{"host":"127.0.0.1","port":12345,"path":"/mcp"},"bearerToken":"a".repeat(40),"connectorBuildId":format!("sha256:{}","c".repeat(64)),"configuration":{},"secrets":[],"dataDirectory":null,"nativePeer":null});
    assert!(decode_bootstrap_frame(&serde_json::to_vec(&value).unwrap()).is_ok());
    let mut bad = value;
    bad["schemaVersion"] = 2.into();
    assert!(decode_bootstrap_frame(&serde_json::to_vec(&bad).unwrap()).is_err());
    bad["schemaVersion"] = 3.into();
    let duplicate = String::from_utf8(serde_json::to_vec(&bad).unwrap())
        .unwrap()
        .replace(
            "\"configuration\":{}",
            "\"configuration\":{\"x\":1,\"x\":2}",
        );
    assert!(decode_bootstrap_frame(duplicate.as_bytes()).is_err());
}

#[test]
fn ready_frame_must_match_the_current_bootstrap_identity() {
    use super::connector_control::decode_ready_frame;
    let ready = serde_json::json!({"schemaVersion":3,"kind":"ready","binding":binding(),"connectorBuildId":format!("sha256:{}","c".repeat(64)),"port":12345});
    let expected: ConnectionBindingV1 = serde_json::from_value(binding()).unwrap();
    assert!(decode_ready_frame(
        &serde_json::to_vec(&ready).unwrap(),
        &expected,
        &format!("sha256:{}", "c".repeat(64)),
        12345
    )
    .is_ok());
    assert!(decode_ready_frame(
        &serde_json::to_vec(&ready).unwrap(),
        &expected,
        &format!("sha256:{}", "d".repeat(64)),
        12345
    )
    .is_err());
}

#[test]
fn native_manifest_schema_recognizes_legacy_and_new_versions_for_update() {
    let schema =
        serde_json::to_value(schemars::schema_for!(super::types::NativeExtensionV1)).unwrap();
    assert_eq!(schema["properties"]["startupEnvelopeVersion"]["minimum"], 2);
    assert_eq!(schema["properties"]["startupEnvelopeVersion"]["maximum"], 3);
}
