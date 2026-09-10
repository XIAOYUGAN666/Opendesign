use std::{future::Future, pin::Pin};

pub(crate) type ApiServerFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;

pub mod commands;
mod launcher;
mod lifecycle;
mod readiness;
mod types;

pub use launcher::{
    development_api_server_command, sanitize_api_server_log_line, ApiServerCommand,
};
pub use lifecycle::ApiServerLifecycleState;
pub use readiness::{probe_api_server, ApiServerReadinessObservation};
pub(crate) use types::{AgentInternalApiToken, TauriInternalApiToken};
pub use types::{
    ApiServerConnection, ApiServerErrorCategory, ApiServerLifecycleSnapshot, ApiServerPublicError,
    PublicApiAccessToken, API_SERVER_HOST,
};
