//! Native policy construction from OpenAI Codex `codex-rs/mxc-sandbox/src/policy.rs`.
//! This adapter accepts the resolved workspace and explicit write grants.

use std::collections::HashMap;
use std::path::{Path, PathBuf};

use anyhow::{Context, Result, ensure};
use mxc_sdk::mxc_common::cmdline::{CommandLineContext, cmdline_from_argv_for_context};
use mxc_sdk::v1::configs::{
    ProcessContainerConfig, ProcessContainerUi, ProcessContainerUiIsolation,
};
use mxc_sdk::v1::{
    ContainerRequest, Containment, FilesystemPolicy, NetworkAction, NetworkEgressPolicy,
    NetworkIngressPolicy, NetworkPeerPolicy, NetworkPolicy, NetworkRulePolicy, UiPolicy,
};

use super::MxcCommand;

pub(super) fn build_request(
    command: &MxcCommand,
    command_cwd: &Path,
    env: HashMap<String, String>,
    volumes: Vec<PathBuf>,
) -> Result<ContainerRequest> {
    ensure!(
        command.command.first().is_some_and(|arg| !arg.is_empty()),
        "MXC requires a program"
    );
    ensure!(
        command.sandbox_policy_cwd.is_absolute() && command_cwd.is_absolute(),
        "relative working directory"
    );
    ensure!(
        command.writable.iter().all(|path| path.is_absolute()),
        "relative write grant"
    );

    // Preserve the spelling sent to PSEC for directory junctions. Canonicalizing a
    // read-only junction into a write root would discard that native restriction.
    let mut readwrite_paths = command.writable.clone();
    readwrite_paths.push(command.sandbox_policy_cwd.clone());
    readwrite_paths.retain(|path| {
        !command
            .readonly
            .iter()
            .chain(&command.denied)
            .any(|protected| path.starts_with(protected))
    });
    readwrite_paths.sort_unstable();
    readwrite_paths.dedup();
    let mut readonly_paths = volumes;
    readonly_paths.extend(command.readonly.iter().cloned());
    for root in &readwrite_paths {
        for name in [".git", ".agents", ".codex", ".aws"] {
            let metadata = root.join(name);
            if metadata.symlink_metadata().is_ok() {
                readonly_paths.push(metadata);
            }
        }
    }
    readonly_paths.retain(|path| !readwrite_paths.contains(path));
    let mut egress = NetworkEgressPolicy {
        default: Some(NetworkAction::Deny),
        ..Default::default()
    };
    if command.allow_loopback {
        egress.allow = Some(vec![NetworkRulePolicy {
            to: Some(vec![
                NetworkPeerPolicy::new("127.0.0.0/8"),
                NetworkPeerPolicy::new("::1/128"),
            ]),
            ..Default::default()
        }]);
    }
    let mut process_container = ProcessContainerConfig::default();
    process_container.capabilities = vec!["registryRead".to_owned()];
    let mut ui = ProcessContainerUi::default();
    ui.isolation = ProcessContainerUiIsolation::Desktop;
    process_container.ui = Some(ui);
    let command_line = match super::cmd_script::cmd_script_command_line(&command.command) {
        Some(script) => script,
        None => cmdline_from_argv_for_context(
            &command.command,
            CommandLineContext::WindowsCreateProcess,
        )?,
    };

    Ok(ContainerRequest {
        working_directory: Some(
            command_cwd
                .to_str()
                .context("non-Unicode working directory")?
                .to_owned(),
        ),
        environment: Some(env.into_iter().collect()),
        filesystem: Some(FilesystemPolicy {
            readwrite_paths: unicode_paths(readwrite_paths)?,
            readonly_paths: unicode_paths(readonly_paths)?,
            denied_paths: unicode_paths(command.denied.clone())?,
            ..Default::default()
        }),
        network: Some(NetworkPolicy {
            egress: Some(egress),
            ingress: Some(NetworkIngressPolicy {
                default: Some(NetworkAction::Deny),
                host_loopback: Some(if command.allow_loopback {
                    NetworkAction::Allow
                } else {
                    NetworkAction::Deny
                }),
            }),
            ..Default::default()
        }),
        ui: Some(UiPolicy {
            disable: false,
            ..Default::default()
        }),
        containment: Containment::ProcessContainer(process_container),
        ..ContainerRequest::new(command_line)
    })
}

fn unicode_paths(paths: Vec<PathBuf>) -> Result<Vec<String>> {
    paths
        .into_iter()
        .map(|path| {
            path.into_os_string()
                .into_string()
                .map_err(|_| anyhow::anyhow!("non-Unicode MXC path"))
        })
        .collect()
}
