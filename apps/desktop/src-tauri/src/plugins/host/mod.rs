//! Package-neutral artifact trust, installation, process, and Agent attachment.

pub mod agent_connection;
pub mod agent_contract_generated;
pub mod agent_contract_validation;
pub mod catalog;
pub mod configuration;
pub(crate) mod connection_observation;
pub(crate) mod connection_scheduler;
#[cfg(windows)]
pub(crate) mod wake_notification;
pub mod credential_store;
pub(crate) mod diagnostics;
pub mod download;
pub mod installer;
pub mod manifest;
pub mod marketplace;
pub mod process;
pub mod routines;
pub mod runtime;
pub mod secrets;
pub(crate) mod snapshot;
pub mod trust;
pub mod types;
