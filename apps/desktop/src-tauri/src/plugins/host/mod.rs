//! Package-neutral artifact trust, installation, process, and Agent attachment.

pub mod agent_connection;
pub mod agent_contract_generated;
pub mod agent_contract_validation;
pub mod catalog;
pub mod configuration;
pub mod connector_control;
pub mod connector_events;
pub mod connector_transport;
pub mod connection_coordinator;
pub mod software_connection;
#[cfg(test)]
mod connector_control_tests;
#[cfg(test)]
mod connector_transport_tests;
#[cfg(test)]
mod software_connection_tests;
#[cfg(test)]
mod connection_coordinator_tests;
pub mod credential_store;
pub(crate) mod diagnostics;
pub mod download;
pub mod installer;
pub mod manifest;
pub mod native_peer;
pub mod marketplace;
pub mod process;
pub mod routines;
pub mod runtime;
pub mod secrets;
pub(crate) mod snapshot;
pub mod trust;
pub mod types;
