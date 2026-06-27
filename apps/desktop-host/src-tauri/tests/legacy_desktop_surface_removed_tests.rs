use std::{fs, path::Path};

const REMOVED_PATH_PARTS: &[(&str, &str)] = &[
    ("src/commands/capabilities", ".rs"),
    ("src/commands/providers", ".rs"),
    ("src/commands/tool_runtime", "_state.rs"),
    ("src/domain/capability", "_registry.rs"),
    ("src/domain/provider", "_manifest.rs"),
    ("src/domain/tool_runtime", "_state.rs"),
    ("src/services/capability", "_registry_store.rs"),
    ("src/services/tool_runtime", "_state_store.rs"),
    ("src/services/provider", "_runtime.rs"),
    ("src/services/provider", "_runtime_registry.rs"),
];

const FORBIDDEN_TOKEN_PARTS: &[(&str, &str)] = &[
    ("get_capability", "_registry"),
    ("get_tool_runtime", "_state"),
    ("set_runtime_tool", "_enabled"),
    ("install", "_provider"),
    ("start", "_provider"),
    ("stop", "_provider"),
    ("refresh_provider", "_health"),
    ("default_capability", "_registry_path"),
    ("default_tool_runtime", "_state_path"),
    ("ProviderRuntime", "Adapter"),
    ("provider", "_runtime"),
    ("OPENDESIGN_CAPABILITY", "_REGISTRY_PATH"),
    ("OPENDESIGN_TOOL_RUNTIME", "_STATE_PATH"),
];

#[test]
fn legacy_desktop_control_plane_files_are_removed() {
    for (left, right) in REMOVED_PATH_PARTS {
        let path = format!("{left}{right}");
        assert!(!Path::new(&path).exists(), "{path}");
    }
}

#[test]
fn current_desktop_shell_does_not_expose_legacy_agent_control_plane() {
    let mut source = String::new();
    collect_rs(Path::new("src"), &mut source);
    for (left, right) in FORBIDDEN_TOKEN_PARTS {
        let token = format!("{left}{right}");
        assert!(!source.contains(&token), "{token}");
    }
}

fn collect_rs(path: &Path, output: &mut String) {
    if path.is_dir() {
        for entry in fs::read_dir(path).expect("read src dir") {
            collect_rs(&entry.expect("dir entry").path(), output);
        }
        return;
    }
    if path.extension().and_then(|value| value.to_str()) == Some("rs") {
        output.push_str(&fs::read_to_string(path).expect("read source"));
    }
}
