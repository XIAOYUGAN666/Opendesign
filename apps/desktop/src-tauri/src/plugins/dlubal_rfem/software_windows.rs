//! Windows-only Dlubal RFEM installation evidence collection.

use super::software::SoftwareEvidence;
use crate::plugins::host::{trust::encode_digest, types::PluginError};
use sha2::{Digest, Sha256};
use std::{
    fs::{File, OpenOptions},
    io::{Read, Seek, SeekFrom},
    mem::size_of,
    os::windows::{
        ffi::OsStrExt,
        fs::{MetadataExt, OpenOptionsExt},
        io::AsRawHandle,
    },
    path::Path,
    ptr::{null, null_mut},
};
use windows_sys::Win32::{
    Foundation::{ERROR_FILE_NOT_FOUND, ERROR_NO_MORE_ITEMS, ERROR_SUCCESS},
    Security::{Cryptography::*, WinTrust::*},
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

fn read_string(key: HKEY, name: &str) -> Result<String, PluginError> {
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

pub(super) fn enumerate() -> Result<Vec<SoftwareEvidence>, PluginError> {
    let mut key = null_mut();
    // Dlubal's machine registry root; RFEM/InstallDirectory/Version are also checked
    // against the installed RFEM 6.14 vendor installer on Windows.
    let code = unsafe {
        RegOpenKeyExW(
            HKEY_LOCAL_MACHINE,
            wide("SOFTWARE\\DLUBAL\\RFEM").as_ptr(),
            0,
            KEY_READ | KEY_WOW64_64KEY,
            &mut key,
        )
    };
    if code == ERROR_FILE_NOT_FOUND {
        return Ok(vec![]);
    }
    if code != ERROR_SUCCESS {
        return Err(PluginError::StorageUnavailable);
    }
    let key = RegistryKey(key);
    let mut output = Vec::new();
    for index in 0..64 {
        let mut name = [0_u16; 256];
        let mut length = name.len() as u32;
        let code = unsafe {
            RegEnumKeyExW(
                key.0,
                index,
                name.as_mut_ptr(),
                &mut length,
                null(),
                null_mut(),
                null_mut(),
                null_mut(),
            )
        };
        if code == ERROR_NO_MORE_ITEMS {
            return Ok(output);
        }
        if code != ERROR_SUCCESS {
            return Err(PluginError::StorageUnavailable);
        }
        let name = String::from_utf16(&name[..length as usize])
            .map_err(|_| PluginError::InvalidContract)?;
        if !name.starts_with("6.")
            || !name
                .bytes()
                .all(|byte| byte.is_ascii_digit() || byte == b'.')
        {
            continue;
        }
        let mut child = null_mut();
        if unsafe {
            RegOpenKeyExW(
                key.0,
                wide(&name).as_ptr(),
                0,
                KEY_READ | KEY_WOW64_64KEY,
                &mut child,
            )
        } != ERROR_SUCCESS
        {
            return Err(PluginError::StorageUnavailable);
        }
        let child = RegistryKey(child);
        let directory = read_string(child.0, "InstallDirectory");
        let version = read_string(child.0, "Version").unwrap_or_default();
        let mut evidence = SoftwareEvidence {
            registry_identity: format!("local-machine/64/RFEM/{name}"),
            canonical_executable: String::new(),
            registry_version: version,
            file_version: String::new(),
            product_version: String::new(),
            architecture: String::new(),
            executable_digest: String::new(),
            trusted_publisher: false,
        };
        if let Ok(directory) = directory {
            let _ = inspect(
                Path::new(&directory).join("bin/RFEM6.exe").as_path(),
                &mut evidence,
            );
        }
        output.push(evidence);
    }
    Err(PluginError::InvalidContract)
}

fn inspect(path: &Path, evidence: &mut SoftwareEvidence) -> Result<(), PluginError> {
    if !path.is_absolute() {
        return Err(PluginError::InvalidContract);
    }
    for parent in path.ancestors() {
        let metadata =
            std::fs::symlink_metadata(parent).map_err(|_| PluginError::InvalidContract)?;
        if metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            return Err(PluginError::InvalidContract);
        }
    }
    let canonical = path
        .canonicalize()
        .map_err(|_| PluginError::InvalidContract)?;
    // Disallow writes and deletion for the complete version/hash/signature inspection.
    let mut file = OpenOptions::new()
        .read(true)
        .share_mode(FILE_SHARE_READ)
        .open(&canonical)
        .map_err(|_| PluginError::InvalidContract)?;
    evidence.canonical_executable = canonical.to_string_lossy().into_owned();
    let mut dos = [0_u8; 64];
    file.read_exact(&mut dos)
        .map_err(|_| PluginError::InvalidContract)?;
    if &dos[..2] != b"MZ" {
        return Err(PluginError::InvalidContract);
    }
    let offset = u32::from_le_bytes(
        dos[60..64]
            .try_into()
            .map_err(|_| PluginError::InvalidContract)?,
    );
    if offset > 16 * 1024 * 1024 {
        return Err(PluginError::InvalidContract);
    }
    file.seek(SeekFrom::Start(offset.into()))
        .map_err(|_| PluginError::InvalidContract)?;
    let mut pe = [0_u8; 6];
    file.read_exact(&mut pe)
        .map_err(|_| PluginError::InvalidContract)?;
    if &pe[..4] != b"PE\0\0" {
        return Err(PluginError::InvalidContract);
    }
    evidence.architecture = if u16::from_le_bytes([pe[4], pe[5]]) == 0x8664 {
        "x86_64"
    } else {
        "unsupported"
    }
    .into();
    let path_wide: Vec<_> = canonical.as_os_str().encode_wide().chain(Some(0)).collect();
    let (file_version, product_version) = versions(&path_wide)?;
    evidence.file_version = file_version;
    evidence.product_version = product_version;
    file.rewind().map_err(|_| PluginError::InvalidContract)?;
    let mut digest = Sha256::new();
    let mut buffer = [0_u8; 65536];
    let mut total = 0;
    loop {
        let length = file
            .read(&mut buffer)
            .map_err(|_| PluginError::InvalidContract)?;
        if length == 0 {
            break;
        }
        total += length;
        if total > 1024 * 1024 * 1024 {
            return Err(PluginError::InvalidContract);
        }
        digest.update(&buffer[..length]);
    }
    evidence.executable_digest = encode_digest(&digest.finalize());
    evidence.trusted_publisher = trusted_publisher(&file, &path_wide);
    Ok(())
}

fn versions(path: &[u16]) -> Result<(String, String), PluginError> {
    unsafe {
        let length = GetFileVersionInfoSizeW(path.as_ptr(), null_mut());
        if length == 0 || length > 1024 * 1024 {
            return Err(PluginError::InvalidContract);
        }
        let mut buffer = vec![0_u8; length as usize];
        if GetFileVersionInfoW(path.as_ptr(), 0, length, buffer.as_mut_ptr().cast()) == 0 {
            return Err(PluginError::InvalidContract);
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
            return Err(PluginError::InvalidContract);
        }
        let info = std::ptr::read_unaligned(info.cast::<VS_FIXEDFILEINFO>());
        if info.dwSignature != 0xfeef04bd {
            return Err(PluginError::InvalidContract);
        }
        let format = |hi: u32, lo: u32| {
            format!(
                "{}.{:02}.{:04}.{}",
                hi >> 16,
                hi & 65535,
                lo >> 16,
                lo & 65535
            )
        };
        Ok((
            format(info.dwFileVersionMS, info.dwFileVersionLS),
            format(info.dwProductVersionMS, info.dwProductVersionLS),
        ))
    }
}

fn trusted_publisher(file: &File, path: &[u16]) -> bool {
    unsafe {
        let mut file_info = WINTRUST_FILE_INFO {
            cbStruct: size_of::<WINTRUST_FILE_INFO>() as u32,
            pcwszFilePath: path.as_ptr(),
            hFile: file.as_raw_handle(),
            ..Default::default()
        };
        let mut trust = WINTRUST_DATA {
            cbStruct: size_of::<WINTRUST_DATA>() as u32,
            dwUIChoice: WTD_UI_NONE,
            fdwRevocationChecks: WTD_REVOKE_NONE,
            dwUnionChoice: WTD_CHOICE_FILE,
            Anonymous: WINTRUST_DATA_0 {
                pFile: &mut file_info,
            },
            dwStateAction: WTD_STATEACTION_VERIFY,
            dwProvFlags: WTD_CACHE_ONLY_URL_RETRIEVAL | WTD_DISABLE_MD2_MD4,
            ..Default::default()
        };
        let mut action = WINTRUST_ACTION_GENERIC_VERIFY_V2;
        let status = WinVerifyTrust(
            null_mut(),
            &mut action,
            (&mut trust as *mut WINTRUST_DATA).cast(),
        );
        let trusted = (|| {
            if status != 0 || trust.hWVTStateData.is_null() {
                return false;
            }
            let data = WTHelperProvDataFromStateData(trust.hWVTStateData);
            if data.is_null() {
                return false;
            }
            let signer = WTHelperGetProvSignerFromChain(data, 0, 0, 0);
            if signer.is_null() {
                return false;
            }
            let cert = WTHelperGetProvCertFromChain(signer, 0);
            if cert.is_null() || (*cert).pCert.is_null() {
                return false;
            }
            let mut organization = [0_u16; 256];
            let count = CertGetNameStringW(
                (*cert).pCert,
                CERT_NAME_ATTR_TYPE,
                0,
                szOID_ORGANIZATION_NAME.cast(),
                organization.as_mut_ptr(),
                organization.len() as u32,
            );
            count > 1
                && count as usize <= organization.len()
                && String::from_utf16(&organization[..count as usize - 1])
                    .is_ok_and(|value| value == "Dlubal Software GmbH")
        })();
        trust.dwStateAction = WTD_STATEACTION_CLOSE;
        WinVerifyTrust(
            null_mut(),
            &mut action,
            (&mut trust as *mut WINTRUST_DATA).cast(),
        );
        trusted
    }
}
