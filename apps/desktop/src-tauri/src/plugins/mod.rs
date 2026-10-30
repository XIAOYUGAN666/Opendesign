//! Plugin Host plus package-owned software integrations.

pub mod commands;
pub mod dlubal_rfem;
pub mod host;
pub mod local_skill_package;
pub mod manager;
pub mod operation;
pub mod presentation;
pub mod rhino;
pub mod skill_files;
pub mod skill_preferences;

#[cfg(all(feature = "plugin-acceptance", not(debug_assertions)))]
compile_error!("plugin-acceptance is restricted to debug acceptance builds");
#[cfg(all(feature = "plugin-acceptance", debug_assertions))]
pub(crate) mod acceptance;
