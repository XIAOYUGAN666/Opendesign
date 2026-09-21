//! Fixed, bounded invocations of Rhino's bundled Yak CLI.

use crate::plugins::host::types::{valid_domain_id, PluginError};
use semver::Version;
use std::{
    ffi::OsStr,
    io::Read,
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::Arc,
    thread,
    time::{Duration, Instant},
};

pub const RHINO_BRIDGE_PACKAGE_ID: &str = "rhino-mcp-bridge";
pub const MAX_YAK_OUTPUT: usize = 64 * 1024;
const YAK_TIMEOUT: Duration = Duration::from_secs(45);

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum YakAction {
    Install(PathBuf),
    List,
    Uninstall,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct YakCommand {
    pub executable: PathBuf,
    pub arguments: Vec<String>,
    pub use_shell: bool,
}

pub fn build_command(yak_executable: impl AsRef<OsStr>, action: YakAction) -> YakCommand {
    let executable = PathBuf::from(yak_executable.as_ref());
    let arguments = match action {
        YakAction::Install(archive) => vec![
            "install".to_owned(),
            archive.as_os_str().to_string_lossy().into_owned(),
        ],
        YakAction::List => vec!["list".to_owned()],
        YakAction::Uninstall => vec!["uninstall".to_owned(), RHINO_BRIDGE_PACKAGE_ID.into()],
    };
    YakCommand {
        executable,
        arguments,
        use_shell: false,
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct YakPackageV1 {
    pub package_id: String,
    pub version: Version,
}

pub fn parse_yak_list(output: &str) -> Result<Vec<YakPackageV1>, PluginError> {
    if output.len() > MAX_YAK_OUTPUT {
        return Err(PluginError::InvalidContract);
    }
    let mut packages = Vec::new();
    let mut seen = std::collections::BTreeSet::new();
    for line in output
        .lines()
        .map(str::trim)
        .filter(|line| !line.is_empty())
    {
        let (package_id, version) = line
            .strip_suffix(')')
            .and_then(|line| line.rsplit_once(" ("))
            .ok_or(PluginError::InvalidContract)?;
        let version = Version::parse(version).map_err(|_| PluginError::InvalidContract)?;
        if !valid_domain_id(package_id)
            || !version.pre.is_empty()
            || !version.build.is_empty()
            || !seen.insert(package_id.to_owned())
        {
            return Err(PluginError::InvalidContract);
        }
        packages.push(YakPackageV1 {
            package_id: package_id.to_owned(),
            version,
        });
    }
    Ok(packages)
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct YakOutput {
    pub stdout: String,
}

/// Narrow adapter so deterministic tests can prove exact command construction without running
/// the Rhino application or any local Yak executable.
pub trait YakProcessRunner: Send + Sync + 'static {
    fn run(&self, command: YakCommand) -> Result<YakOutput, PluginError>;
}

#[derive(Clone)]
pub struct YakClient {
    executable: PathBuf,
    runner: Arc<dyn YakProcessRunner>,
}

impl YakClient {
    pub fn new(executable: PathBuf, runner: Arc<dyn YakProcessRunner>) -> Self {
        Self { executable, runner }
    }

    pub fn install(&self, verified_archive: &Path) -> Result<(), PluginError> {
        self.runner
            .run(build_command(
                &self.executable,
                YakAction::Install(verified_archive.to_path_buf()),
            ))
            .map(|_| ())
    }

    pub fn list(&self) -> Result<Vec<YakPackageV1>, PluginError> {
        let output = self
            .runner
            .run(build_command(&self.executable, YakAction::List))?;
        parse_yak_list(&output.stdout)
    }

    pub fn uninstall(&self) -> Result<(), PluginError> {
        self.runner
            .run(build_command(&self.executable, YakAction::Uninstall))
            .map(|_| ())
    }
}

#[derive(Default)]
pub struct SystemYakRunner;

impl YakProcessRunner for SystemYakRunner {
    fn run(&self, command: YakCommand) -> Result<YakOutput, PluginError> {
        #[cfg(windows)]
        {
            execute_windows(command)
        }
        #[cfg(not(windows))]
        {
            let _ = command;
            Err(PluginError::StorageUnavailable)
        }
    }
}

#[cfg(windows)]
fn execute_windows(command: YakCommand) -> Result<YakOutput, PluginError> {
    use crate::process_tree::ProcessTreeGuard;
    use std::os::windows::process::CommandExt;
    use windows_sys::Win32::System::Threading::CREATE_SUSPENDED;

    if command.use_shell
        || !command.executable.is_absolute()
        || !matches!(
            command.executable.file_name().and_then(OsStr::to_str),
            Some(name) if name.eq_ignore_ascii_case("Yak.exe")
        )
    {
        return Err(PluginError::InvalidContract);
    }
    let mut process = Command::new(&command.executable);
    process
        .args(&command.arguments)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        // Yak supports an environment-provided publishing token for CI. It must never inherit
        // that ambient credential from the desktop host during local install/list/uninstall.
        .env_remove("YAK_TOKEN")
        .creation_flags(CREATE_SUSPENDED);
    let mut child = process
        .spawn()
        .map_err(|_| PluginError::StorageUnavailable)?;
    let job = match ProcessTreeGuard::attach_and_resume(child.id()) {
        Ok(job) => job,
        Err(_) => {
            reap_child(&mut child);
            return Err(PluginError::StorageUnavailable);
        }
    };
    let stdout = child.stdout.take().ok_or(PluginError::StorageUnavailable)?;
    let stderr = child.stderr.take().ok_or(PluginError::StorageUnavailable)?;
    let (stdout_rx, stdout_thread) = drain_pipe(stdout);
    let (stderr_rx, stderr_thread) = drain_pipe(stderr);
    let deadline = Instant::now() + YAK_TIMEOUT;
    let status = loop {
        match child
            .try_wait()
            .map_err(|_| PluginError::StorageUnavailable)?
        {
            Some(status) => break status,
            None if Instant::now() >= deadline => {
                drop(job);
                reap_child(&mut child);
                let _ = stdout_thread.join();
                let _ = stderr_thread.join();
                return Err(PluginError::ProviderStartFailed);
            }
            None => thread::sleep(Duration::from_millis(20)),
        }
    };
    // Closing the kill-on-close Job Object also removes any unexpected descendants Yak left
    // behind after its own process exited.
    drop(job);
    let (stdout, stdout_truncated) = stdout_rx
        .recv_timeout(Duration::from_secs(2))
        .map_err(|_| PluginError::StorageUnavailable)?;
    let (_stderr, stderr_truncated) = stderr_rx
        .recv_timeout(Duration::from_secs(2))
        .map_err(|_| PluginError::StorageUnavailable)?;
    stdout_thread
        .join()
        .map_err(|_| PluginError::StorageUnavailable)?;
    stderr_thread
        .join()
        .map_err(|_| PluginError::StorageUnavailable)?;
    if stdout_truncated || stderr_truncated {
        return Err(PluginError::InvalidContract);
    }
    if !status.success() {
        return Err(PluginError::StorageUnavailable);
    }
    let stdout = String::from_utf8(stdout).map_err(|_| PluginError::InvalidContract)?;
    Ok(YakOutput { stdout })
}

#[cfg(windows)]
fn drain_pipe<R: Read + Send + 'static>(
    mut pipe: R,
) -> (
    std::sync::mpsc::Receiver<(Vec<u8>, bool)>,
    thread::JoinHandle<()>,
) {
    let (sender, receiver) = std::sync::mpsc::channel();
    let worker = thread::spawn(move || {
        let mut output = Vec::with_capacity(MAX_YAK_OUTPUT);
        let mut truncated = false;
        let mut buffer = [0_u8; 8192];
        loop {
            match pipe.read(&mut buffer) {
                Ok(0) | Err(_) => break,
                Ok(count) => {
                    let remaining = MAX_YAK_OUTPUT.saturating_sub(output.len());
                    let kept = count.min(remaining);
                    output.extend_from_slice(&buffer[..kept]);
                    truncated |= kept != count;
                }
            }
        }
        let _ = sender.send((output, truncated));
    });
    (receiver, worker)
}

#[cfg(windows)]
fn reap_child(child: &mut Child) {
    let _ = child.kill();
    let _ = child.wait();
}
