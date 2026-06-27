use std::path::PathBuf;

pub fn opendesign_data_dir() -> PathBuf {
    std::env::var("APPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(|_| PathBuf::from(".opendesign"))
        .join("OpenDesign")
}

pub fn default_tool_history_path() -> PathBuf {
    opendesign_data_dir()
        .join("tool-history")
        .join("recent.json")
}

pub fn default_mcp_server_config_path() -> PathBuf {
    opendesign_data_dir()
        .join("mcp-server-config")
        .join("current.json")
}
