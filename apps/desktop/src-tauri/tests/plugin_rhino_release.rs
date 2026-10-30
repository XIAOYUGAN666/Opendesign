use desktop_core::plugins::host::{
    installer::Installer,
    trust::{canonical_bytes, sha256},
    types::{PluginError, ReleaseManifestV1},
};
use desktop_core::plugins::rhino::Package;
use serde_json::{json, Value};
use std::{fs, path::PathBuf};
use tempfile::TempDir;

#[path = "fixtures/plugins/rhino_release.rs"]
mod rhino_release;

#[test]
fn rhino_release_shape_round_trips_exactly_with_native_identity() {
    let value = rhino_release::release();
    let decoded = ReleaseManifestV1::decode(&serde_json::to_vec(&value).unwrap())
        .expect("signed Rhino connector-plus-native manifest is valid");
    Package::validate_release(&decoded).expect("release matches Rhino package policy");
    let actual = serde_json::to_value(decoded).unwrap();

    assert_eq!(actual, value);
    assert_eq!(actual["packageId"], "rhino");
    assert_eq!(actual["pluginVersion"], "0.1.0");
    assert_eq!(actual["artifactVariantId"], "windows-x86_64-rhino-8");
    assert_eq!(
        actual["components"],
        json!([
            {"kind":"connector", "id":"rhino"},
            {"kind":"native", "id":"rhino-mcp-bridge"}
        ])
    );
    assert_eq!(actual["module"], "rhino_mcp.managed_bootstrap");
    assert_eq!(
        actual["mcp"],
        json!({"transport":"streamable-http", "path":"/mcp"})
    );
    assert_eq!(
        actual["native"]["relativePath"],
        "native/rhino-mcp-bridge-0.1.0-rh8-win.yak"
    );
    assert_eq!(actual["native"]["pluginId"], rhino_release::PLUGIN_ID);
    assert!(actual["native"]["sha256"]
        .as_str()
        .unwrap()
        .bytes()
        .all(|byte| !byte.is_ascii_uppercase()));
}

#[test]
fn rhino_native_metadata_rejects_unsafe_paths_invalid_digests_and_unknown_fields() {
    let valid = rhino_release::release();
    for (field, value) in [
        ("relativePath", json!("../RhinoMcpBridge.rhp")),
        ("sha256", json!(format!("sha256:{}A", "5".repeat(63)))),
        ("contractVersion", json!(0)),
        ("pluginId", json!("00000000-0000-0000-0000-000000000000")),
        ("version", json!("0.1.0-rc.1")),
    ] {
        let mut changed = valid.clone();
        changed["native"][field] = value;
        assert!(
            ReleaseManifestV1::decode(&serde_json::to_vec(&changed).unwrap()).is_err(),
            "native.{field}"
        );
    }

    let mut extra: Value = valid;
    extra["native"]["unexpected"] = json!(true);
    assert!(ReleaseManifestV1::decode(&serde_json::to_vec(&extra).unwrap()).is_err());
}

struct NativeReleaseTree {
    _root: TempDir,
    directory: PathBuf,
    installer: Installer,
    release: ReleaseManifestV1,
}

fn native_release_tree(mismatch: Option<&str>) -> NativeReleaseTree {
    let files = vec![
        ("runtime/python/python.exe", b"connector-fixture".to_vec()),
        (
            "native/rhino-mcp-bridge-0.1.0-rh8-win.yak",
            b"yak-fixture".to_vec(),
        ),
        ("contracts/protocol.json", b"{\"protocol\":1}\n".to_vec()),
        (
            "contracts/tool-catalog.json",
            b"{\"normalizationVersion\":1,\"tools\":[]}".to_vec(),
        ),
        (
            "contracts/connector-build.json",
            b"{\"buildInputs\":[]}".to_vec(),
        ),
        ("SBOM.spdx.json", b"test sbom".to_vec()),
    ];
    let tool_catalog: Value = serde_json::from_slice(&files[3].1).unwrap();
    let mut value = rhino_release::release();
    value["native"]["sha256"] = json!(sha256(&files[1].1));
    value["native"]["contractDigest"] = json!(sha256(&files[2].1));
    value["connectorBuildId"] = json!(sha256(&files[4].1));
    value["toolCatalogDigest"] = json!(sha256(&canonical_bytes(&tool_catalog).unwrap()));
    value["sbomDigest"] = json!(sha256(&files[5].1));

    let inventory = json!({
        "schemaVersion": 1,
        "files": files.iter().map(|(path, bytes)| json!({
            "path": path,
            "byteLength": bytes.len(),
            "sha256": sha256(bytes),
        })).collect::<Vec<_>>()
    });
    let inventory_bytes = canonical_bytes(&inventory).unwrap();
    value["filesDigest"] = json!(sha256(&inventory_bytes));

    match mismatch {
        Some("native") => value["native"]["sha256"] = json!(sha256(b"another yak")),
        Some("contract") => value["native"]["contractDigest"] = json!(sha256(b"other contract")),
        Some("connector") => value["connectorBuildId"] = json!(sha256(b"other connector build")),
        Some("tool") => value["toolCatalogDigest"] = json!(sha256(b"other tool catalog")),
        Some("sbom") => value["sbomDigest"] = json!(sha256(b"other sbom")),
        Some("files") => value["filesDigest"] = json!(sha256(b"other file manifest")),
        _ => {}
    }
    let release = ReleaseManifestV1::decode(&canonical_bytes(&value).unwrap()).unwrap();
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let directory = root.path().join("staging").join("rhino-fixture");
    fs::create_dir_all(&directory).unwrap();
    for (path, bytes) in &files {
        let destination = directory.join(path);
        fs::create_dir_all(destination.parent().unwrap()).unwrap();
        fs::write(destination, bytes).unwrap();
    }
    fs::write(directory.join("file-manifest.json"), inventory_bytes).unwrap();
    fs::write(
        directory.join("manifest.json"),
        canonical_bytes(&release).unwrap(),
    )
    .unwrap();
    if mismatch == Some("file") {
        fs::write(
            directory.join("native/rhino-mcp-bridge-0.1.0-rh8-win.yak"),
            b"tampered yak",
        )
        .unwrap();
    }
    let directory = fs::canonicalize(directory).unwrap();

    NativeReleaseTree {
        _root: root,
        directory,
        installer,
        release,
    }
}

#[test]
fn composite_connector_and_yak_layout_verifies_without_rfem_preview_or_notices() {
    let tree = native_release_tree(None);

    tree.installer
        .verify_directory(&tree.directory, &tree.release)
        .expect("verified connector + Yak release layout");
}

#[test]
fn composite_layout_rejects_each_mismatched_signed_digest_before_activation() {
    for mismatch in [
        "native",
        "contract",
        "connector",
        "tool",
        "sbom",
        "files",
        "file",
    ] {
        let tree = native_release_tree(Some(mismatch));

        assert_eq!(
            tree.installer
                .verify_directory(&tree.directory, &tree.release),
            Err(PluginError::Tampered),
            "{mismatch}"
        );
        assert!(tree.installer.records().unwrap().installations.is_empty());
    }
}
