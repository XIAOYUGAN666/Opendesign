use desktop_core::plugins::types::ReleaseManifestV1;
use serde_json::json;

#[path = "fixtures/plugins/mod.rs"]
mod fixtures;
use fixtures::release;

#[test]
fn release_contract_round_trips_exactly_and_rejects_unknown_fields() {
    let value = release();
    let parsed = ReleaseManifestV1::decode(&serde_json::to_vec(&value).unwrap()).unwrap();
    assert_eq!(serde_json::to_value(parsed).unwrap(), value);
    let mut extra = value;
    extra["command"] = json!("powershell");
    assert!(ReleaseManifestV1::decode(&serde_json::to_vec(&extra).unwrap()).is_err());
}

#[test]
fn release_never_substitutes_an_incompatible_runtime_or_prerelease() {
    for (key, value) in [
        ("pluginVersion", json!("0.2.0-rc.1")),
        ("releaseSequence", json!(0)),
        ("entrypoint", json!("../../python.exe")),
        ("providerBuildId", json!("sha256:bad")),
        ("hostContract", json!({"min": 2, "max": 3})),
        (
            "adapter",
            json!({"distribution":"dlubal.api", "version":"2.15.0"}),
        ),
        (
            "software",
            json!({"product":"dlubal-rfem", "major":6, "supportedBuilds":["6.14.0013.250"]}),
        ),
    ] {
        let mut changed = release();
        changed[key] = value;
        assert!(
            ReleaseManifestV1::decode(&serde_json::to_vec(&changed).unwrap()).is_err(),
            "{key}"
        );
    }
}
