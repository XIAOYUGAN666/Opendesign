//! Adapted from OpenAI Codex `codex-rs/mxc-sandbox/src/transport.rs`.

use std::collections::HashMap;

use anyhow::{Context, Result};

use super::{MxcCommand, environment_transport};

pub(super) fn encode(command: &MxcCommand, env: &mut HashMap<String, String>) -> Result<()> {
    for key in ["SystemDrive", "LOCALAPPDATA", "SystemRoot"] {
        let value = std::env::var(key)
            .ok()
            .filter(|value| !value.is_empty())
            .with_context(|| format!("MXC requires nonempty Unicode host {key}"))?;
        env.retain(|name, _| !name.eq_ignore_ascii_case(key));
        env.insert(key.to_owned(), value);
    }
    environment_transport::encode(&serde_json::to_string(command)?, env)
}

pub(super) fn decode(env: &mut HashMap<String, String>) -> Result<MxcCommand> {
    let payload = environment_transport::decode_and_scrub(env)?;
    serde_json::from_str(&payload).context("invalid MXC launcher request")
}
