pub mod agent_connection;
pub mod catalog;
pub mod commands;
pub mod download;
pub mod installer;
pub mod lifecycle;
pub mod manager;
pub mod secrets;
pub mod software_detection;
#[cfg(windows)]
mod software_windows;
pub mod trust;
pub mod types;
