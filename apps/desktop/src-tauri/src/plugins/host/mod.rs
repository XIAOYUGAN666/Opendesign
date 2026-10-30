//! Package-neutral artifact trust, installation, process, and Agent attachment.

pub mod agent_connection;
pub mod agent_contract_generated;
pub mod agent_contract_validation;
pub mod catalog;
pub mod configuration;
pub mod connection_coordinator;
#[cfg(test)]
mod connection_coordinator_tests;
pub mod connector_control;
#[cfg(test)]
mod connector_control_tests;
pub mod connector_events;
pub mod connector_transport;
#[cfg(test)]
mod connector_transport_tests;
pub mod credential_store;
pub(crate) mod diagnostics;
pub mod download;
pub mod installer;
pub mod manifest;
pub mod marketplace;
pub mod native_peer;
pub mod process;
pub mod routines;
pub mod runtime;
pub mod secrets;
pub(crate) mod snapshot;
pub mod software_connection;
#[cfg(test)]
mod software_connection_tests;
pub mod trust;
pub mod types;
