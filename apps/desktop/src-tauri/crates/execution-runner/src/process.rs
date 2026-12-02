mod job;

use std::collections::HashMap;
use std::os::windows::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};

use anyhow::{Context, Result, ensure};
use windows_sys::Win32::System::Threading::{CREATE_NO_WINDOW, CREATE_SUSPENDED};

use crate::{mxc, protocol::PermissionProfile};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProcessBackend {
    WindowsMxc,
    Host,
}

impl ProcessBackend {
    pub fn for_profile(profile: PermissionProfile, bypass_sandbox: bool) -> Self {
        if profile == PermissionProfile::FullAccess || bypass_sandbox {
            Self::Host
        } else {
            Self::WindowsMxc
        }
    }
}

pub struct RunningProcess {
    pub child: Child,
    job: Option<job::ProcessTreeGuard>,
}

impl RunningProcess {
    pub fn close_tree(&mut self) {
        self.job.take();
    }
}

pub struct LaunchRequest<'a> {
    pub backend: ProcessBackend,
    pub argv: Vec<String>,
    pub cwd: &'a Path,
    pub workspace: &'a Path,
    pub writable: Vec<PathBuf>,
    pub readonly: Vec<PathBuf>,
    pub denied: Vec<PathBuf>,
    pub inputs: Option<PathBuf>,
    pub proxy: Option<&'a str>,
    pub socks: Option<&'a str>,
    pub stdin: Stdio,
}

pub fn launch(request: LaunchRequest<'_>) -> Result<RunningProcess> {
    let LaunchRequest {
        backend,
        argv,
        cwd,
        workspace,
        writable,
        mut readonly,
        denied,
        inputs,
        proxy,
        socks,
        stdin,
    } = request;
    let mut child_env = std::env::vars()
        .filter(|(name, _)| !is_control_environment(name))
        .collect::<HashMap<_, _>>();
    if let Some(inputs) = inputs {
        child_env.insert(
            "ATTACHMENTS_DIR".to_owned(),
            inputs
                .to_str()
                .context("invalid attachment input directory")?
                .to_owned(),
        );
        readonly.push(inputs);
    }
    let mut command = match backend {
        ProcessBackend::Host => {
            let (program, args) = argv.split_first().context("missing program")?;
            let mut command = Command::new(program);
            if let Some(script) = mxc::cmd_script_body(&argv) {
                command.args(["/s", "/c"]).raw_arg(format!(r#""{script}""#));
            } else {
                command.args(args);
            }
            command
        }
        ProcessBackend::WindowsMxc => {
            ensure!(mxc::is_available(), "Windows sandbox is unavailable");
            child_env.retain(|key, _| !is_proxy_environment(key));
            if let Some(endpoint) = proxy {
                for protocol in ["HTTP_PROXY", "HTTPS_PROXY"] {
                    child_env.insert(protocol.to_owned(), endpoint.to_owned());
                }
            }
            if let Some(endpoint) = socks {
                child_env.insert("ALL_PROXY".to_owned(), endpoint.to_owned());
            }
            let mut command = Command::new(std::env::current_exe()?);
            command.args(mxc::create_command_args(mxc::CreateMxcCommandArgsParams {
                command: argv,
                sandbox_policy_cwd: workspace,
                writable,
                readonly,
                denied,
                allow_loopback: proxy.is_some(),
                env: &mut child_env,
            })?);
            command
        }
    };
    let mut child = command
        .current_dir(cwd)
        .env_clear()
        .envs(child_env)
        .stdin(stdin)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .creation_flags(CREATE_NO_WINDOW | CREATE_SUSPENDED)
        .spawn()?;
    let job = match job::ProcessTreeGuard::attach_and_resume(child.id()) {
        Ok(job) => job,
        Err(error) => {
            let _ = child.kill();
            let _ = child.wait();
            return Err(error.into());
        }
    };
    Ok(RunningProcess {
        job: Some(job),
        child,
    })
}

fn is_proxy_environment(name: &str) -> bool {
    ["HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"]
        .iter()
        .any(|key| name.eq_ignore_ascii_case(key))
}

fn is_control_environment(name: &str) -> bool {
    let name = name.to_ascii_uppercase();
    name == "ATTACHMENTS_DIR"
        || name.starts_with("AGENT_SERVER_")
        || name.starts_with("API_SERVER_")
        || name.starts_with("EXECUTION_RUNNER_")
        || name.starts_with("EXECUTION_SANDBOX_LAUNCH_")
}
