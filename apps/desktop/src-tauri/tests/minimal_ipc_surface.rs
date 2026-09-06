use std::{
    fs,
    path::{Path, PathBuf},
};

use serde_json::Value;

const ALLOWED_RUST_SOURCE: [&str; 10] = [
    "src/agent_server/commands.rs",
    "src/agent_server/launcher.rs",
    "src/agent_server/lifecycle.rs",
    "src/agent_server/mod.rs",
    "src/agent_server/port.rs",
    "src/agent_server/process_tree.rs",
    "src/agent_server/readiness.rs",
    "src/agent_server/types.rs",
    "src/lib.rs",
    "src/main.rs",
];

fn collect_rust_files(root: &Path, current: &Path, output: &mut Vec<String>) {
    for entry in fs::read_dir(current).expect("read Rust source directory") {
        let entry = entry.expect("read Rust source entry");
        let path = entry.path();
        if path.is_dir() {
            collect_rust_files(root, &path, output);
        } else if path.extension().and_then(|value| value.to_str()) == Some("rs") {
            let relative = path
                .strip_prefix(root)
                .expect("Rust path under source root")
                .to_string_lossy()
                .replace('\\', "/");
            output.push(relative);
        }
    }
}

#[test]
fn tauri_surface_is_only_the_agent_server_feature() {
    let manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let source_root = manifest.join("src");
    let mut actual = Vec::new();
    collect_rust_files(&manifest, &source_root, &mut actual);
    actual.sort();
    let mut expected = ALLOWED_RUST_SOURCE.map(str::to_string).to_vec();
    expected.sort();
    assert_eq!(actual, expected);

    let config: Value = serde_json::from_str(
        &fs::read_to_string(manifest.join("tauri.conf.json")).expect("read Tauri config"),
    )
    .expect("parse Tauri config");
    assert_eq!(config["productName"], "OpenDesign");
    assert_eq!(config["mainBinaryName"], "OpenDesign");
    assert_eq!(config["identifier"], "ai.opendesign.desktop");
    assert_eq!(config["app"]["windows"][0]["title"], "OpenDesign");

    let capabilities: Value = serde_json::from_str(
        &fs::read_to_string(manifest.join("capabilities/default.json")).expect("read capabilities"),
    )
    .expect("parse capabilities");
    assert_eq!(
        capabilities["description"],
        "Default permissions for OpenDesign."
    );
    assert_eq!(
        capabilities["permissions"],
        serde_json::json!([
            "core:default",
            "core:window:allow-minimize",
            "core:window:allow-toggle-maximize",
            "core:window:allow-close",
            "core:window:allow-start-dragging"
        ])
    );

    assert!(!manifest.join(".env.example").exists());
    let cargo = fs::read_to_string(manifest.join("Cargo.toml")).expect("read Cargo manifest");
    for dependency in ["anyhow", "chrono", "dotenvy", "getrandom"] {
        assert!(!cargo
            .lines()
            .any(|line| line.trim_start().starts_with(&format!("{dependency} ="))));
    }
    assert!(!cargo.contains(", \"net\""));

    let source = actual
        .iter()
        .map(|relative| fs::read_to_string(manifest.join(relative)).expect("read source"))
        .collect::<Vec<_>>()
        .join("\n");
    for forbidden in [
        concat!("stop_", "agent_server"),
        concat!("mcp", "_server"),
        concat!("r", "fem"),
        concat!("plugin", "_catalog"),
        concat!("control", "_token"),
        "dotenvy",
        "--no-reload",
    ] {
        assert!(
            !source.contains(forbidden),
            "forbidden source token: {forbidden}"
        );
    }
}
