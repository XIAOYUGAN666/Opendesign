use desktop_core::plugins::{
    host::types::Compatibility,
    rhino::{
        software::{assess, detect_from_evidence},
        state::{InstallationStateV1, RhinoPackageState, SoftwareStateV1},
    },
};

#[path = "fixtures/plugins/rhino.rs"]
mod rhino;

#[test]
fn no_rhino_installation_returns_no_detected_software() {
    assert!(detect_from_evidence(&[], &[7; 32]).is_empty());
}

#[test]
fn rhino_8_x64_with_bundled_yak_is_compatible() {
    let evidence = rhino::software_evidence();
    let identity = assess(&evidence, &[7; 32]);

    assert_eq!(identity.compatibility, Compatibility::Compatible);
    assert_eq!(identity.product, "rhino");
    assert_eq!(identity.exact_build, "8.0.25004.12345");
    assert_eq!(identity.architecture, "x86_64");
}

#[test]
fn wrong_major_and_architecture_fail_closed_as_unsupported() {
    let mut evidence = rhino::software_evidence();
    evidence.file_version = "7.0.25004.12345".into();
    assert_eq!(
        assess(&evidence, &[7; 32]).compatibility,
        Compatibility::UnsupportedBuild
    );

    evidence = rhino::software_evidence();
    evidence.architecture = "x86".into();
    assert_eq!(
        assess(&evidence, &[7; 32]).compatibility,
        Compatibility::UnsupportedBuild
    );
}

#[test]
fn missing_or_mismatched_rhino_executable_is_invalid() {
    let mut evidence = rhino::software_evidence();
    evidence.rhino_executable = None;
    assert_eq!(
        assess(&evidence, &[7; 32]).compatibility,
        Compatibility::InvalidInstallation
    );

    evidence = rhino::software_evidence();
    evidence.rhino_executable = Some(std::path::PathBuf::from(r"C:\fixture\other\Rhino.exe"));
    assert_eq!(
        assess(&evidence, &[7; 32]).compatibility,
        Compatibility::InvalidInstallation
    );
}

#[test]
fn missing_non_file_and_reparse_yak_are_invalid() {
    let mut evidence = rhino::software_evidence();
    evidence.yak_executable = None;
    assert_eq!(
        assess(&evidence, &[7; 32]).compatibility,
        Compatibility::InvalidInstallation
    );

    evidence = rhino::software_evidence();
    evidence.yak_is_regular_file = false;
    assert_eq!(
        assess(&evidence, &[7; 32]).compatibility,
        Compatibility::InvalidInstallation
    );

    evidence = rhino::software_evidence();
    evidence.yak_is_reparse_point = true;
    assert_eq!(
        assess(&evidence, &[7; 32]).compatibility,
        Compatibility::InvalidInstallation
    );
}

#[test]
fn public_identity_is_opaque_and_contains_no_install_paths() {
    let evidence = rhino::software_evidence();
    let identity = assess(&evidence, &[7; 32]);
    let json = serde_json::to_string(&identity).expect("safe public DTO");

    assert!(!json.contains("C:\\fixture"));
    assert!(!json.contains("McNeel"));
    assert!(!json.contains("Rhino.exe"));
    assert!(!json.contains("Yak.exe"));
    assert_ne!(
        identity.safe_identity,
        assess(&evidence, &[8; 32]).safe_identity
    );
}

#[test]
fn native_installation_state_does_not_claim_a_software_connection() {
    let root = tempfile::tempdir().unwrap();
    let state = RhinoPackageState::open(root.path()).unwrap();
    let initial = state.snapshot().unwrap();
    assert_eq!(initial.software_state, SoftwareStateV1::NotDetected);
    assert_eq!(
        initial.installation_state,
        InstallationStateV1::NotInstalled
    );
    assert!(!serde_json::to_value(&initial)
        .unwrap()
        .to_string()
        .contains("connection"));
    assert!(!serde_json::to_value(&initial)
        .unwrap()
        .to_string()
        .contains("attachment"));

    state.set_software(SoftwareStateV1::Compatible).unwrap();
    state
        .set_installation(InstallationStateV1::ActivationPending)
        .unwrap();
    let updated = state.snapshot().unwrap();
    assert_eq!(updated.software_state, SoftwareStateV1::Compatible);
    assert_eq!(
        updated.installation_state,
        InstallationStateV1::ActivationPending
    );
    assert!(!serde_json::to_value(&updated)
        .unwrap()
        .to_string()
        .contains("connection"));
    assert!(!serde_json::to_value(&updated)
        .unwrap()
        .to_string()
        .contains("attachment"));
}
