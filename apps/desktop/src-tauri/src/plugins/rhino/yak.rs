//! Fixed, bounded invocations of Rhino's bundled Yak CLI.

use crate::plugins::host::types::PluginError;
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
    parse_yak_list_bytes(output.as_bytes())
}

/// Yak writes its package directory using the Windows console code page when stdout is
/// redirected. The directory is not an identity we need to decode; package IDs and versions
/// are ASCII. Parse those fields as bytes so non-UTF-8 user directories remain supported.
pub fn parse_yak_list_bytes(output: &[u8]) -> Result<Vec<YakPackageV1>, PluginError> {
    if output.len() > MAX_YAK_OUTPUT {
        return Err(PluginError::InvalidContract);
    }

    let mut lines = output
        .split(|byte| *byte == b'\n')
        .map(|line| line.trim_ascii())
        .filter(|line| !line.is_empty());
    if lines
        .next()
        .and_then(|line| line.strip_prefix(b"Package directory:"))
        .is_none_or(|directory| directory.trim_ascii().is_empty())
    {
        return Err(PluginError::InvalidContract);
    }

    let mut managed_package = None;
    for line in lines {
        let (package_id, version) = line
            .strip_suffix(b")")
            .and_then(|line| {
                line.windows(2)
                    .rposition(|pair| pair == b" (")
                    .map(|at| (&line[..at], &line[at + 2..]))
            })
            .filter(|(package_id, version)| !package_id.is_empty() && !version.is_empty())
            .ok_or(PluginError::InvalidContract)?;
        if package_id != RHINO_BRIDGE_PACKAGE_ID.as_bytes() {
            continue;
        }
        if managed_package.is_some() {
            return Err(PluginError::InvalidContract);
        }
        let version = std::str::from_utf8(version)
            .map_err(|_| PluginError::InvalidContract)
            .and_then(|version| {
                Version::parse(version).map_err(|_| PluginError::InvalidContract)
            })?;
        if !version.pre.is_empty() || !version.build.is_empty() {
            return Err(PluginError::InvalidContract);
        }
        managed_package = Some(YakPackageV1 {
            package_id: RHINO_BRIDGE_PACKAGE_ID.to_owned(),
            version,
        });
    }
    Ok(managed_package.into_iter().collect())
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct YakOutput {
    pub stdout: Vec<u8>,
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
        parse_yak_list_bytes(&output.stdout)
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

fn decode_yak_stdout(
    action: &str,
    stdout: Vec<u8>,
    truncated: bool,
) -> Result<Vec<u8>, PluginError> {
    match action {
        // Only `list` output is parsed as a Host-side protocol. Install/uninstall output is
        // informational and may be localized or much larger than the bounded capture buffer.
        "install" | "uninstall" => Ok(Vec::new()),
        "list" if !truncated => Ok(stdout),
        "list" => Err(PluginError::InvalidContract),
        _ => Err(PluginError::InvalidContract),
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
                return Err(PluginError::ConnectorStartFailed);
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
    let (_stderr, _stderr_truncated) = stderr_rx
        .recv_timeout(Duration::from_secs(2))
        .map_err(|_| PluginError::StorageUnavailable)?;
    stdout_thread
        .join()
        .map_err(|_| PluginError::StorageUnavailable)?;
    stderr_thread
        .join()
        .map_err(|_| PluginError::StorageUnavailable)?;
    if !status.success() {
        return Err(PluginError::StorageUnavailable);
    }
    let action = command
        .arguments
        .first()
        .map(String::as_str)
        .ok_or(PluginError::InvalidContract)?;
    let stdout = decode_yak_stdout(action, stdout, stdout_truncated)?;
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn install_output_is_not_a_host_contract() {
        assert_eq!(
            decode_yak_stdout("install", vec![0xff], true),
            Ok(Vec::new())
        );
    }

    #[test]
    fn list_output_remains_bounded_without_decoding_directory() {
        assert_eq!(
            decode_yak_stdout("list", b"rhino-mcp-bridge (0.1.0)".to_vec(), false),
            Ok(b"rhino-mcp-bridge (0.1.0)".to_vec())
        );
        assert_eq!(
            decode_yak_stdout("list", vec![b'x'; MAX_YAK_OUTPUT + 1], true),
            Err(PluginError::InvalidContract)
        );
        assert_eq!(decode_yak_stdout("list", vec![0xff], false), Ok(vec![0xff]));
    }

    #[test]
    fn parses_yak_8_package_directory_and_vendor_version_rows() {
        let packages = parse_yak_list(
            "Package directory: C:\\Users\\Example\\packages\\8.0\n\nDlubal-plugin (8.614.9.2)\nrhino-mcp-bridge (0.1.0)\nrhinomcp (0.4.1.1)\n",
        )
        .expect("Yak 8 package list");
        assert_eq!(
            packages,
            vec![YakPackageV1 {
                package_id: RHINO_BRIDGE_PACKAGE_ID.into(),
                version: Version::parse("0.1.0").expect("valid managed version"),
            }]
        );
    }
}
