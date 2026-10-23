//! Source layout only. Synthetic signatures are format/trust tests, never runnable assets.
use std::path::{Path, PathBuf};

pub fn fixture_source_root() -> PathBuf {
    std::env::var_os("MANAGED_PLUGIN_FIXTURE_SOURCE")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            Path::new(env!("CARGO_MANIFEST_DIR"))
                .ancestors()
                .nth(4)
                .unwrap()
                .join("opendesign-plugins/tests/fixtures/fixture-engineering")
        })
}

pub fn prepare_unified_fixture(package_id: &str, directory: &Path) -> PathBuf {
    let source = fixture_source_root();
    let bytes = std::fs::read(source.join("plugin.json")).expect("fixture source root required");
    let mut manifest: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    manifest["name"] = serde_json::json!(package_id);
    manifest["extensions"]["io.github.xiaoyugan666.native"]["components"][0]["id"] =
        serde_json::json!(package_id);
    std::fs::create_dir_all(directory.join("skills/fixture-workflow")).unwrap();
    std::fs::copy(
        source.join("skills/fixture-workflow/SKILL.md"),
        directory.join("skills/fixture-workflow/SKILL.md"),
    )
    .unwrap();
    std::fs::write(
        directory.join("configuration.schema.json"),
        br#"{"type":"object","additionalProperties":false,"properties":{}}"#,
    )
    .unwrap();
    let module = directory.join("provider/fixture_engineering");
    std::fs::create_dir_all(&module).unwrap();
    std::fs::copy(
        source.join("provider/fixture_engineering/managed_bootstrap.py"),
        module.join("managed_bootstrap.py"),
    )
    .unwrap();
    let path = directory.join("plugin.json");
    std::fs::write(&path, serde_json::to_vec(&manifest).unwrap()).unwrap();
    path
}

pub fn fixture_signed_release() -> desktop_core::plugins::host::catalog::SignedReleaseV1 {
    use desktop_core::plugins::host::{
        catalog::{ArchiveV1, SignedReleaseV1},
        types::ReleaseManifestV1,
    };
    use ed25519_dalek::{Signer, SigningKey};
    // Legacy v1 is deliberately retained solely to exercise the active production trust seam.
    // The actual source/staged native declaration is startup2 and is not this synthetic receipt.
    let mut release = super::release();
    release["packageId"] = serde_json::json!("fixture-engineering");
    release["module"] = serde_json::json!("fixture_engineering.managed_bootstrap");
    release["components"][0]["id"] = serde_json::json!("fixture-engineering");
    let release: ReleaseManifestV1 = serde_json::from_value(release).unwrap();
    let mut signed = SignedReleaseV1 {
        release, archive: ArchiveV1 {
            url: "https://github.com/XIAOYUGAN666/opendesign-plugin-releases/releases/download/internal-fixture/fixture-engineering.zip".into(),
            byte_length: 1, sha256: format!("sha256:{}", "e".repeat(64)),
        }, publisher_key_id: "internal-fixture-only".into(), not_before: 1, expires_at: 9999,
        revoked: false, signature: String::new(),
    };
    signed.signature = SigningKey::from_bytes(&[9; 32])
        .sign(&signed.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    signed
}
