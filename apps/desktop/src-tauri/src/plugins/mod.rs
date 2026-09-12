pub mod catalog;
pub mod download;
pub mod installer;
pub mod secrets;
pub mod software_detection;
#[cfg(windows)]
mod software_windows;
pub mod trust;
pub mod types;
