//! Rhino 8 installation evidence and safe, opaque software identities.

use crate::plugins::host::{
    trust::sha256,
    types::{Compatibility, PluginError, SoftwareIdentityV1},
};
use std::path::{Path, PathBuf};

const RHINO_8_REGISTRY_ID: &str = "local-machine/64/McNeel/Rhinoceros/8.0/Install";

/// Native-only evidence. It intentionally has no serialization implementation and is never an
/// IPC payload; only [`SoftwareIdentityV1`] leaves this module.
#[derive(Clone, Debug)]
pub struct SoftwareEvidence {
    pub registry_identity: String,
    pub install_path: PathBuf,
    pub system_path: PathBuf,
    pub rhino_executable: Option<PathBuf>,
    pub file_version: String,
    pub architecture: String,
    pub executable_digest: String,
    pub executable_is_regular_file: bool,
    pub executable_is_reparse_point: bool,
    pub yak_executable: Option<PathBuf>,
    pub yak_is_regular_file: bool,
    pub yak_is_reparse_point: bool,
}

/// A verified detection result. Paths are available only to Tauri package code and are never
/// serialized, persisted in a journal, or returned to a WebView.
#[derive(Clone, Debug)]
pub struct VerifiedRhinoInstallation {
    pub identity: SoftwareIdentityV1,
    pub(super) rhino_executable: PathBuf,
    pub(super) yak_executable: PathBuf,
    pub(super) executable_digest: String,
}

pub fn assess(evidence: &SoftwareEvidence, salt: &[u8; 32]) -> SoftwareIdentityV1 {
    let major = parse_major(&evidence.file_version);
    let expected_executable = windows_join(&evidence.system_path, "Rhino.exe");
    let expected_yak = windows_join(&evidence.system_path, "Yak.exe");
    let valid_paths = evidence.registry_identity == RHINO_8_REGISTRY_ID
        && is_windows_absolute(&evidence.install_path)
        && is_windows_absolute(&evidence.system_path)
        && windows_path_is_within(&evidence.system_path, &evidence.install_path)
        && evidence
            .rhino_executable
            .as_deref()
            .is_some_and(|path| windows_path_equal(path, &expected_executable))
        && evidence
            .yak_executable
            .as_deref()
            .is_some_and(|path| windows_path_equal(path, &expected_yak));
    let valid_executables = evidence.executable_is_regular_file
        && !evidence.executable_is_reparse_point
        && evidence.yak_is_regular_file
        && !evidence.yak_is_reparse_point
        && valid_digest(&evidence.executable_digest);
    let compatible_architecture = evidence.architecture == "x86_64";
    let compatibility = if !valid_paths || !valid_executables || major.is_none() {
        Compatibility::InvalidInstallation
    } else if major != Some(8) || !compatible_architecture {
        Compatibility::UnsupportedBuild
    } else {
        Compatibility::Compatible
    };

    let mut identity_material = salt.to_vec();
    for field in [
        evidence.registry_identity.as_bytes(),
        evidence.install_path.to_string_lossy().as_bytes(),
        evidence.system_path.to_string_lossy().as_bytes(),
        evidence
            .rhino_executable
            .as_deref()
            .map_or_else(|| "missing".into(), |path| path.to_string_lossy())
            .as_bytes(),
        evidence.file_version.as_bytes(),
        evidence.architecture.as_bytes(),
        evidence.executable_digest.as_bytes(),
        evidence
            .yak_executable
            .as_deref()
            .map_or_else(|| "missing".into(), |path| path.to_string_lossy())
            .as_bytes(),
    ] {
        identity_material.extend_from_slice(&(field.len() as u64).to_le_bytes());
        identity_material.extend_from_slice(field);
    }
    let opaque = sha256(&identity_material);

    SoftwareIdentityV1 {
        safe_identity: format!("si_{}", &opaque[7..39]),
        display_name: "Rhino 8".into(),
        product: "rhino".into(),
        exact_build: if major.is_some() {
            evidence.file_version.clone()
        } else {
            String::new()
        },
        architecture: if compatible_architecture {
            "x86_64"
        } else {
            "unsupported"
        }
        .into(),
        compatibility,
    }
}

pub fn detect_from_evidence(
    evidence: &[SoftwareEvidence],
    salt: &[u8; 32],
) -> Vec<SoftwareIdentityV1> {
    evidence.iter().map(|value| assess(value, salt)).collect()
}

pub fn detect(salt: &[u8; 32]) -> Result<Vec<SoftwareIdentityV1>, PluginError> {
    let evidence = enumerate()?;
    Ok(detect_from_evidence(&evidence, salt))
}

pub fn compatible_installation(
    identity: &str,
    salt: &[u8; 32],
) -> Result<VerifiedRhinoInstallation, PluginError> {
    enumerate()?
        .into_iter()
        .find_map(|evidence| {
            let detected = assess(&evidence, salt);
            if detected.safe_identity != identity
                || detected.compatibility != Compatibility::Compatible
            {
                return None;
            }
            Some(VerifiedRhinoInstallation {
                identity: detected,
                rhino_executable: evidence.rhino_executable?,
                yak_executable: evidence.yak_executable?,
                executable_digest: evidence.executable_digest,
            })
        })
        .ok_or(PluginError::InvalidContract)
}

pub fn load_salt(root: &Path) -> Result<[u8; 32], PluginError> {
    use std::{
        fs::{File, OpenOptions},
        io::{Read, Write},
    };

    let path = root.join("software-identity-salt.bin");
    let mut salt = [0_u8; 32];
    match std::fs::symlink_metadata(&path) {
        Ok(metadata) => {
            if metadata.file_type().is_symlink()
                || !metadata.is_file()
                || metadata.len() != salt.len() as u64
            {
                return Err(PluginError::Tampered);
            }
            #[cfg(windows)]
            {
                use std::os::windows::fs::MetadataExt;
                if metadata.file_attributes() & 0x400 != 0 {
                    return Err(PluginError::Tampered);
                }
            }
            let mut file = File::open(path).map_err(|_| PluginError::StorageUnavailable)?;
            file.read_exact(&mut salt)
                .map_err(|_| PluginError::StorageUnavailable)?;
            let mut extra = [0_u8; 1];
            if file
                .read(&mut extra)
                .map_err(|_| PluginError::StorageUnavailable)?
                != 0
            {
                return Err(PluginError::Tampered);
            }
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            getrandom::fill(&mut salt).map_err(|_| PluginError::StorageUnavailable)?;
            let mut file = OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(path)
                .map_err(|_| PluginError::StorageUnavailable)?;
            file.write_all(&salt)
                .map_err(|_| PluginError::StorageUnavailable)?;
            file.sync_all()
                .map_err(|_| PluginError::StorageUnavailable)?;
        }
        Err(_) => return Err(PluginError::StorageUnavailable),
    }
    Ok(salt)
}

#[cfg(windows)]
fn enumerate() -> Result<Vec<SoftwareEvidence>, PluginError> {
    windows::enumerate()
}

#[cfg(not(windows))]
fn enumerate() -> Result<Vec<SoftwareEvidence>, PluginError> {
    Ok(Vec::new())
}

#[cfg(windows)]
pub(super) fn running_image_identity(path: &Path) -> Option<(String, String, String)> {
    let (version, architecture, digest, regular, reparse) = windows::inspect_rhino(path)?;
    (regular && !reparse).then_some((version, architecture, digest))
}

fn parse_major(version: &str) -> Option<u32> {
    if version.len() > 32 {
        return None;
    }
    let mut parts = version.split('.');
    let all: Vec<_> = version.split('.').collect();
    if all.len() != 4
        || all.iter().any(|part| {
            part.is_empty() || part.len() > 8 || !part.bytes().all(|byte| byte.is_ascii_digit())
        })
    {
        return None;
    }
    parts.next()?.parse::<u32>().ok()
}

fn valid_digest(value: &str) -> bool {
    value.strip_prefix("sha256:").is_some_and(|hex| {
        hex.len() == 64
            && hex
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    })
}

fn is_windows_absolute(path: &Path) -> bool {
    let value = path.to_string_lossy().replace('/', "\\");
    let bytes = value.as_bytes();
    (bytes.len() >= 3 && bytes[1] == b':' && bytes[2] == b'\\') || value.starts_with("\\\\")
}

fn windows_join(directory: &Path, file: &str) -> String {
    format!(
        "{}\\{}",
        directory.to_string_lossy().trim_end_matches(['\\', '/']),
        file
    )
}

fn normalize_windows_path(path: &Path) -> String {
    path.to_string_lossy()
        .replace('/', "\\")
        .to_ascii_lowercase()
}

fn windows_path_equal(left: &Path, right: &str) -> bool {
    normalize_windows_path(left) == right.replace('/', "\\").to_ascii_lowercase()
}

fn windows_path_is_within(path: &Path, parent: &Path) -> bool {
    let path = normalize_windows_path(path);
    let parent = normalize_windows_path(parent)
        .trim_end_matches('\\')
        .to_owned();
    path.strip_prefix(&parent)
        .is_some_and(|suffix| suffix.starts_with('\\') && suffix.len() > 1)
}

#[cfg(windows)]
mod windows {
    use super::{SoftwareEvidence, RHINO_8_REGISTRY_ID};
    use sha2::{Digest, Sha256};
    use std::{
        fs::{self, OpenOptions},
        io::{Read, Seek, SeekFrom},
        mem::size_of,
        os::windows::{
            ffi::OsStrExt,
            fs::{MetadataExt, OpenOptionsExt},
        },
        path::{Path, PathBuf},
        ptr::{null, null_mut},
    };
    use windows_sys::Win32::{
        Foundation::{ERROR_FILE_NOT_FOUND, ERROR_SUCCESS},
        Storage::FileSystem::*,
        System::Registry::*,
    };

    fn wide(value: &str) -> Vec<u16> {
        value.encode_utf16().chain(Some(0)).collect()
    }

    struct RegistryKey(HKEY);

    impl Drop for RegistryKey {
        fn drop(&mut self) {
            unsafe {
                RegCloseKey(self.0);
            }
        }
    }

    fn read_string(
        key: HKEY,
        name: &str,
    ) -> Result<String, crate::plugins::host::types::PluginError> {
        use crate::plugins::host::types::PluginError;
        let mut buffer = [0_u16; 2048];
        let mut length = (buffer.len() * 2) as u32;
        let code = unsafe {
            RegGetValueW(
                key,
                null(),
                wide(name).as_ptr(),
                RRF_RT_REG_SZ,
                null_mut(),
                buffer.as_mut_ptr().cast(),
                &mut length,
            )
        };
        if code != ERROR_SUCCESS
            || length < 2
            || length as usize > buffer.len() * 2
            || !length.is_multiple_of(2)
        {
            return Err(PluginError::InvalidContract);
        }
        let data = &buffer[..length as usize / 2];
        if data.last() != Some(&0) || data[..data.len() - 1].contains(&0) {
            return Err(PluginError::InvalidContract);
        }
        String::from_utf16(&data[..data.len() - 1]).map_err(|_| PluginError::InvalidContract)
    }

    pub(super) fn enumerate(
    ) -> Result<Vec<SoftwareEvidence>, crate::plugins::host::types::PluginError> {
        use crate::plugins::host::types::PluginError;
        let mut key = null_mut();
        let status = unsafe {
            RegOpenKeyExW(
                HKEY_LOCAL_MACHINE,
                wide("SOFTWARE\\McNeel\\Rhinoceros\\8.0\\Install").as_ptr(),
                0,
                KEY_READ | KEY_WOW64_64KEY,
                &mut key,
            )
        };
        if status == ERROR_FILE_NOT_FOUND {
            return Ok(Vec::new());
        }
        if status != ERROR_SUCCESS {
            return Err(PluginError::StorageUnavailable);
        }
        let key = RegistryKey(key);
        // McNeel documents both values: InstallPath is the Rhino installation directory and
        // Path is the System directory. Read both instead of deriving a guessed Program Files path.
        let install_path = PathBuf::from(read_string(key.0, "InstallPath")?);
        let system_path = PathBuf::from(read_string(key.0, "Path")?);
        Ok(vec![inspect(install_path, system_path)])
    }

    fn inspect(install_path: PathBuf, system_path: PathBuf) -> SoftwareEvidence {
        let mut evidence = SoftwareEvidence {
            registry_identity: RHINO_8_REGISTRY_ID.into(),
            install_path: PathBuf::new(),
            system_path: PathBuf::new(),
            rhino_executable: None,
            file_version: String::new(),
            architecture: String::new(),
            executable_digest: String::new(),
            executable_is_regular_file: false,
            executable_is_reparse_point: false,
            yak_executable: None,
            yak_is_regular_file: false,
            yak_is_reparse_point: false,
        };
        let Some(install) = canonical_directory(&install_path) else {
            return evidence;
        };
        let Some(system) = canonical_directory(&system_path) else {
            return evidence;
        };
        evidence.install_path = install.clone();
        evidence.system_path = system.clone();
        let rhino_path = system.join("Rhino.exe");
        let yak_path = system.join("Yak.exe");
        evidence.rhino_executable = Some(rhino_path.clone());
        evidence.yak_executable = Some(yak_path.clone());
        if let Some((version, architecture, digest, regular, reparse)) = inspect_rhino(&rhino_path)
        {
            evidence.file_version = version;
            evidence.architecture = if native_windows_x64() {
                architecture
            } else {
                "unsupported".into()
            };
            evidence.executable_digest = digest;
            evidence.executable_is_regular_file = regular;
            evidence.executable_is_reparse_point = reparse;
        }
        if let Some((regular, reparse)) = inspect_file(&yak_path) {
            evidence.yak_is_regular_file = regular;
            evidence.yak_is_reparse_point = reparse;
        }
        evidence
    }

    fn native_windows_x64() -> bool {
        use std::mem::zeroed;
        use windows_sys::Win32::System::SystemInformation::{
            GetNativeSystemInfo, PROCESSOR_ARCHITECTURE_AMD64, SYSTEM_INFO,
        };
        unsafe {
            let mut information: SYSTEM_INFO = zeroed();
            GetNativeSystemInfo(&mut information);
            information.Anonymous.Anonymous.wProcessorArchitecture == PROCESSOR_ARCHITECTURE_AMD64
        }
    }

    fn canonical_directory(path: &Path) -> Option<PathBuf> {
        if !path.is_absolute() || !parents_are_not_reparse(path) {
            return None;
        }
        let canonical = path.canonicalize().ok()?;
        fs::metadata(&canonical).ok()?.is_dir().then_some(canonical)
    }

    fn parents_are_not_reparse(path: &Path) -> bool {
        path.ancestors().all(|parent| {
            fs::symlink_metadata(parent).is_ok_and(|metadata| {
                metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT == 0
            })
        })
    }

    fn inspect_file(path: &Path) -> Option<(bool, bool)> {
        let metadata = fs::symlink_metadata(path).ok()?;
        let reparse = metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0;
        Some((metadata.is_file() && !reparse, reparse))
    }

    pub(super) fn inspect_rhino(path: &Path) -> Option<(String, String, String, bool, bool)> {
        let metadata = fs::symlink_metadata(path).ok()?;
        let reparse = metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0;
        if !metadata.is_file() || reparse || !parents_are_not_reparse(path) {
            return Some((String::new(), String::new(), String::new(), false, reparse));
        }
        let canonical = path.canonicalize().ok()?;
        let mut file = OpenOptions::new()
            .read(true)
            .share_mode(FILE_SHARE_READ)
            .open(&canonical)
            .ok()?;
        let mut dos = [0_u8; 64];
        if file.read_exact(&mut dos).is_err() || &dos[..2] != b"MZ" {
            return Some((String::new(), String::new(), String::new(), false, false));
        }
        let offset = u32::from_le_bytes(dos[60..64].try_into().ok()?);
        if offset > 16 * 1024 * 1024 || file.seek(SeekFrom::Start(offset.into())).is_err() {
            return Some((String::new(), String::new(), String::new(), false, false));
        }
        let mut pe = [0_u8; 6];
        if file.read_exact(&mut pe).is_err() || &pe[..4] != b"PE\0\0" {
            return Some((String::new(), String::new(), String::new(), false, false));
        }
        let architecture = if u16::from_le_bytes([pe[4], pe[5]]) == 0x8664 {
            "x86_64"
        } else {
            "unsupported"
        }
        .to_owned();
        let path_wide: Vec<_> = canonical.as_os_str().encode_wide().chain(Some(0)).collect();
        let version = file_version(&path_wide).unwrap_or_default();
        file.rewind().ok()?;
        let mut digest = Sha256::new();
        let mut buffer = [0_u8; 65536];
        let mut total = 0_u64;
        loop {
            let count = file.read(&mut buffer).ok()?;
            if count == 0 {
                break;
            }
            total = total.checked_add(count as u64)?;
            if total > 1024 * 1024 * 1024 {
                return Some((String::new(), architecture, String::new(), false, false));
            }
            digest.update(&buffer[..count]);
        }
        let hex = digest
            .finalize()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        Some((version, architecture, format!("sha256:{hex}"), true, false))
    }

    fn file_version(path: &[u16]) -> Option<String> {
        unsafe {
            let length = GetFileVersionInfoSizeW(path.as_ptr(), null_mut());
            if length == 0 || length > 1024 * 1024 {
                return None;
            }
            let mut buffer = vec![0_u8; length as usize];
            if GetFileVersionInfoW(path.as_ptr(), 0, length, buffer.as_mut_ptr().cast()) == 0 {
                return None;
            }
            let mut info = null_mut();
            let mut size = 0;
            if VerQueryValueW(
                buffer.as_ptr().cast(),
                wide("\\").as_ptr(),
                &mut info,
                &mut size,
            ) == 0
                || info.is_null()
                || size < size_of::<VS_FIXEDFILEINFO>() as u32
            {
                return None;
            }
            let info = std::ptr::read_unaligned(info.cast::<VS_FIXEDFILEINFO>());
            if info.dwSignature != 0xfeef04bd {
                return None;
            }
            Some(format!(
                "{}.{}.{}.{}",
                info.dwFileVersionMS >> 16,
                info.dwFileVersionMS & 65535,
                info.dwFileVersionLS >> 16,
                info.dwFileVersionLS & 65535
            ))
        }
    }
}
