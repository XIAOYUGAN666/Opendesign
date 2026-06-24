use std::path::PathBuf;

pub fn opendesign_data_dir() -> PathBuf {
    std::env::var("APPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(|_| PathBuf::from(".opendesign"))
        .join("OpenDesign")
}

pub fn default_tool_registry_path() -> PathBuf {
    opendesign_data_dir()
        .join("tool-registry")
        .join("current.json")
}

pub fn default_tool_history_path() -> PathBuf {
    opendesign_data_dir()
        .join("tool-history")
        .join("recent.json")
}

pub fn default_tool_runtime_state_path() -> PathBuf {
    opendesign_data_dir()
        .join("tool-runtime-state")
        .join("current.json")
}

pub fn default_capability_registry_path() -> PathBuf {
    opendesign_data_dir()
        .join("capability-registry")
        .join("current.json")
}
