//! Adapted from OpenAI Codex `codex-rs/mxc-sandbox/src/windows.rs`.

use std::collections::HashMap;
use std::os::windows::ffi::OsStrExt;
use std::path::{Path, PathBuf};

use anyhow::{Result, ensure};
use windows_sys::Win32::Storage::FileSystem::{GetDriveTypeW, GetLogicalDrives};
use windows_sys::Win32::System::WindowsProgramming::DRIVE_REMOTE;

pub(super) fn run() -> Result<i32> {
    ensure!(
        super::is_available(),
        "native MXC is unavailable on this Windows build"
    );
    let mut env = std::env::vars_os()
        .map(|(key, value)| {
            let key = key
                .into_string()
                .map_err(|_| anyhow::anyhow!("invalid environment name"))?;
            let value = value
                .into_string()
                .map_err(|_| anyhow::anyhow!("invalid environment value"))?;
            Ok((key, value))
        })
        .collect::<Result<HashMap<_, _>>>()?;
    let command = super::transport::decode(&mut env)?;
    let command_cwd = std::env::current_dir()?;
    let volumes = volume_roots(&command.sandbox_policy_cwd, &command_cwd)?;
    let request = super::policy::build_request(&command, &command_cwd, env, volumes)?;
    super::native::launch(request)
}

fn volume_roots(policy_cwd: &Path, command_cwd: &Path) -> Result<Vec<PathBuf>> {
    let mask = unsafe { GetLogicalDrives() };
    ensure!(mask != 0, "cannot enumerate Windows volumes");
    let mut volumes: Vec<PathBuf> = (0..26)
        .filter(|index| mask & (1 << index) != 0)
        .map(|index| PathBuf::from(format!("{}:\\", (b'A' + index as u8) as char)))
        .filter(|root| {
            let wide = root
                .as_os_str()
                .encode_wide()
                .chain([0])
                .collect::<Vec<_>>();
            let drive_type = unsafe { GetDriveTypeW(wide.as_ptr()) };
            drive_type != DRIVE_REMOTE
                || policy_cwd.starts_with(root)
                || command_cwd.starts_with(root)
        })
        .collect();
    for cwd in [policy_cwd, command_cwd] {
        if let Some(root) = cwd.ancestors().last() {
            volumes.push(root.to_path_buf());
        }
    }
    volumes.sort_unstable();
    volumes.dedup();
    Ok(volumes)
}
