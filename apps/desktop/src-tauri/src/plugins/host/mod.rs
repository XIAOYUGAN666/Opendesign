//! Package-neutral artifact trust, installation, process, and Agent attachment.

pub mod agent_connection;
pub mod catalog;
pub(crate) mod diagnostics;
pub mod download;
pub mod installer;
pub mod manifest;
pub mod process;
pub(crate) mod snapshot;
pub mod trust;
pub mod types;
