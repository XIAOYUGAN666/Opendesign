//! Native MXC helper adapted from OpenAI Codex `codex-rs/mxc-sandbox/src/lib.rs`.
//! OpenDesign supplies the actual project and approved writable paths.

mod availability;
mod cmd_script;
mod environment_transport;
mod native;
mod policy;
mod transport;
mod windows;

use std::collections::HashMap;
use std::path::{Path, PathBuf};

use anyhow::{Result, ensure};
use serde::{Deserialize, Serialize};

pub const HELPER_ARG: &str = "--mxc-helper";

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct MxcCommand {
    sandbox_policy_cwd: PathBuf,
    writable: Vec<PathBuf>,
    #[serde(default)]
    readonly: Vec<PathBuf>,
    #[serde(default)]
    denied: Vec<PathBuf>,
    command: Vec<String>,
    allow_loopback: bool,
}

pub struct CreateMxcCommandArgsParams<'a> {
    pub command: Vec<String>,
    pub sandbox_policy_cwd: &'a Path,
    pub writable: Vec<PathBuf>,
    pub readonly: Vec<PathBuf>,
    pub denied: Vec<PathBuf>,
    pub allow_loopback: bool,
    pub env: &'a mut HashMap<String, String>,
}

pub fn create_command_args(args: CreateMxcCommandArgsParams<'_>) -> Result<Vec<String>> {
    ensure!(
        args.sandbox_policy_cwd.is_absolute(),
        "MXC requires absolute policy directory"
    );
    ensure!(
        args.writable.iter().all(|path| path.is_absolute()),
        "MXC requires absolute grants"
    );
    ensure!(
        args.command.first().is_some_and(|arg| !arg.is_empty()),
        "MXC requires a program"
    );
    transport::encode(
        &MxcCommand {
            sandbox_policy_cwd: args.sandbox_policy_cwd.to_path_buf(),
            writable: args.writable,
            readonly: args.readonly,
            denied: args.denied,
            command: args.command,
            allow_loopback: args.allow_loopback,
        },
        args.env,
    )?;
    Ok(vec![HELPER_ARG.to_owned()])
}

pub fn is_available() -> bool {
    availability::is_available()
}

pub(crate) fn cmd_script_body(argv: &[String]) -> Option<&str> {
    cmd_script::cmd_script_command_line(argv).and_then(|_| argv.get(2).map(String::as_str))
}

pub fn run_main() -> ! {
    match windows::run() {
        Ok(exit_code) => std::process::exit(exit_code),
        Err(_) => {
            eprintln!("The Windows sandbox could not start the command.");
            std::process::exit(125);
        }
    }
}
