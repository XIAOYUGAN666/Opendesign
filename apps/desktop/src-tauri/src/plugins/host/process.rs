//! Fixed, isolated Connector process construction and process-tree ownership.

use std::{
    path::{Path, PathBuf},
    process::Stdio,
};

use tokio::process::Command;
use zeroize::{Zeroize, Zeroizing};

use super::types::PluginError;
use crate::process_tree::ProcessTreeGuard;

pub(crate) fn generation_bearer() -> Result<Zeroizing<String>, PluginError> {
    let mut bytes = Zeroizing::new([0_u8; 32]);
    getrandom::fill(bytes.as_mut()).map_err(|_| PluginError::ConnectorStartFailed)?;
    let token = Zeroizing::new(bytes.iter().map(|byte| format!("{byte:02x}")).collect());
    bytes.zeroize();
    Ok(token)
}

pub(crate) fn connector_command(
    executable: &Path,
    working_directory: &Path,
    module: &str,
) -> Result<Command, PluginError> {
    if !valid_module_name(module) || !executable.is_absolute() || !working_directory.is_absolute() {
        return Err(PluginError::InvalidContract);
    }

    let executable = process_path(executable)?;
    let working_directory = process_path(working_directory)?;
    let mut command = Command::new(executable);
    command
        .args(["-I", "-s", "-B", "-m", module])
        .current_dir(working_directory)
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .kill_on_drop(true);
    for name in [
        "SystemRoot",
        "WINDIR",
        "TEMP",
        "TMP",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
    ] {
        if let Some(value) = std::env::var_os(name) {
            command.env(name, value);
        }
    }
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command
            .as_std_mut()
            .creation_flags(0x0000_0004 | 0x0000_0200);
    }
    Ok(command)
}

pub(crate) fn attach_process_tree(pid: u32) -> Result<ProcessTreeGuard, PluginError> {
    ProcessTreeGuard::attach_and_resume(pid).map_err(|_| PluginError::ConnectorStartFailed)
}

fn valid_module_name(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 256
        && value.split('.').all(|part| {
            !part.is_empty()
                && part
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || byte == b'_')
        })
}

#[cfg(windows)]
fn process_path(path: &Path) -> Result<PathBuf, PluginError> {
    use std::os::windows::ffi::{OsStrExt, OsStringExt};
    use windows_sys::Win32::Storage::FileSystem::GetShortPathNameW;

    let source = path
        .as_os_str()
        .encode_wide()
        .chain(std::iter::once(0))
        .collect::<Vec<_>>();
    let mut target = vec![0_u16; 32_768];
    let length =
        unsafe { GetShortPathNameW(source.as_ptr(), target.as_mut_ptr(), target.len() as u32) }
            as usize;
    if length == 0 || length >= target.len() {
        return Err(PluginError::ConnectorStartFailed);
    }
    Ok(std::ffi::OsString::from_wide(&target[..length]).into())
}

#[cfg(not(windows))]
fn process_path(path: &Path) -> Result<PathBuf, PluginError> {
    if path.is_absolute() {
        Ok(path.to_path_buf())
    } else {
        Err(PluginError::InvalidContract)
    }
}
