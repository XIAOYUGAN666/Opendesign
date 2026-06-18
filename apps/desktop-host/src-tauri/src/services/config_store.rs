use std::path::PathBuf;

pub fn default_tool_registry_path() -> PathBuf {
    let base = std::env::var("APPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(|_| PathBuf::from(".opendesign"));
    base.join("OpenDesign")
        .join("tool-registry")
        .join("current.json")
}
