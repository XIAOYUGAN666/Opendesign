use desktop_core::plugins::rhino::software::SoftwareEvidence;
use std::path::PathBuf;

pub const RHINO_SYSTEM: &str = r"C:\fixture\Rhino 8\System";

pub fn software_evidence() -> SoftwareEvidence {
    let system = PathBuf::from(RHINO_SYSTEM);
    SoftwareEvidence {
        registry_identity: "local-machine/64/McNeel/Rhinoceros/8.0/Install".into(),
        install_path: PathBuf::from(r"C:\fixture\Rhino 8"),
        system_path: system.clone(),
        rhino_executable: Some(system.join("Rhino.exe")),
        file_version: "8.0.25004.12345".into(),
        architecture: "x86_64".into(),
        executable_digest: format!("sha256:{}", "a".repeat(64)),
        executable_is_regular_file: true,
        executable_is_reparse_point: false,
        yak_executable: Some(system.join("Yak.exe")),
        yak_is_regular_file: true,
        yak_is_reparse_point: false,
    }
}
