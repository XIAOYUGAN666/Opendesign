//! Authenticated, generation-scoped control channel between Tauri and the Rhino plug-in.
//!
//! This is a private host integration boundary: no pipe data, process identity, or lease token is
//! exposed through Tauri IPC or Agent MCP discovery.

use std::{
    path::{Path, PathBuf},
    sync::{Arc, Mutex},
    time::Duration,
};

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use tokio::io::{AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt};
use zeroize::Zeroizing;

use crate::plugins::host::types::{valid_digest, PluginError, ReleaseManifestV1, MAX_REVISION};

use super::{
    software::VerifiedRhinoInstallation,
    state::{InstallationStateV1, SoftwareStateV1},
};

pub const CONTROL_PIPE_PATH: &str = r"\\.\pipe\rhino-mcp-control-v1";
const CONTROL_PROTOCOL: &str = "rhino-mcp-control-v1";
const MAX_CONTROL_FRAME_SIZE: usize = 64 * 1024;
const FRAME_DEADLINE: Duration = Duration::from_secs(5);
const BRIDGE_PLUGIN_ID: &str = "74a1e8f4-1134-4686-a3e5-ee8bf393dec9";

/// Identity authorized by the signed outer release. It includes the native protocol and
/// capability digests, so a Bridge cannot attach merely by claiming a version string.
#[derive(Clone)]
pub struct BridgeReleaseIdentity {
    pub package_id: String,
    pub bridge_version: semver::Version,
    pub plugin_id: uuid::Uuid,
    pub contract_version: u32,
    pub contract_digest: String,
    pub capability_digest: String,
    pub connector_build_id: String,
    pub supported_builds: Vec<String>,
}

impl BridgeReleaseIdentity {
    pub fn from_release(release: &ReleaseManifestV1) -> Result<Self, PluginError> {
        super::Package::validate_release(release)?;
        let native = release
            .native
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        let capability_digest = native
            .capability_digest
            .as_ref()
            .ok_or(PluginError::InvalidContract)?;
        if !valid_digest(&native.contract_digest) || !valid_digest(capability_digest) {
            return Err(PluginError::InvalidContract);
        }
        Ok(Self {
            package_id: release.package_id.clone(),
            bridge_version: native.version.clone(),
            plugin_id: native.plugin_id,
            contract_version: native.contract_version,
            contract_digest: native.contract_digest.clone(),
            capability_digest: capability_digest.clone(),
            connector_build_id: release.connector_build_id.clone(),
            supported_builds: release.software.supported_builds.clone(),
        })
    }
}

/// Native-only evidence gathered from the kernel pipe handle and the process handle returned by
/// Windows. It is never serialized or included in an error.
pub struct BridgeProcessEvidence {
    pub process_id: u32,
    pub user_sid: String,
    pub elevated: bool,
    pub image_path: PathBuf,
    pub file_version: String,
    pub architecture: String,
    pub executable_digest: String,
    pub is_alive: bool,
    pub process_lifetime: Option<Arc<BridgeProcessLifetime>>,
}

/// Expected Rhino process identity, derived from an installation Tauri already verified.
pub struct BridgeProcessExpectation {
    pub user_sid: String,
    pub elevated: bool,
    pub image_path: PathBuf,
    pub exact_build: String,
    pub architecture: String,
    pub executable_digest: String,
    pub supported_builds: Vec<String>,
}

impl BridgeProcessExpectation {
    #[cfg(windows)]
    pub fn for_current_user(
        installation: &VerifiedRhinoInstallation,
        supported_builds: Vec<String>,
    ) -> Result<Self, PluginError> {
        let (user_sid, elevated) = windows::current_process_principal()?;
        let image_path = std::fs::canonicalize(&installation.rhino_executable)
            .map_err(|_| PluginError::AttachmentRejected)?;
        Ok(Self {
            user_sid,
            elevated,
            image_path,
            exact_build: installation.identity.exact_build.clone(),
            architecture: installation.identity.architecture.clone(),
            executable_digest: installation.executable_digest.clone(),
            supported_builds,
        })
    }
}

pub fn validate_process_identity(
    pipe_process_id: u32,
    expected: &BridgeProcessExpectation,
    evidence: &BridgeProcessEvidence,
) -> Result<(), PluginError> {
    if pipe_process_id == 0
        || evidence.process_id != pipe_process_id
        || !evidence.is_alive
        || evidence.user_sid != expected.user_sid
        || evidence.elevated != expected.elevated
        || normalize_windows_path(&evidence.image_path)
            != normalize_windows_path(&expected.image_path)
        || evidence.file_version != expected.exact_build
        || !expected
            .supported_builds
            .iter()
            .any(|build| build == &evidence.file_version)
        || expected.architecture != "x86_64"
        || evidence.architecture != "x86_64"
        || !valid_digest(&expected.executable_digest)
        || evidence.executable_digest != expected.executable_digest
        || !valid_digest(&evidence.executable_digest)
    {
        return Err(PluginError::AttachmentRejected);
    }
    Ok(())
}

fn normalize_windows_path(path: &Path) -> String {
    path.to_string_lossy()
        .replace('/', "\\")
        .trim_end_matches('\\')
        .to_ascii_lowercase()
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct BridgeAdmissionState {
    pub software: SoftwareStateV1,
    pub installation: InstallationStateV1,
}

pub fn validate_admission_state(state: BridgeAdmissionState) -> Result<(), PluginError> {
    if state.software == SoftwareStateV1::Compatible
        && matches!(
            state.installation,
            InstallationStateV1::Installed | InstallationStateV1::ActivationPending
        )
    {
        Ok(())
    } else {
        Err(PluginError::AttachmentRejected)
    }
}

#[derive(Clone, Default)]
pub struct BridgeControlState {
    active_generation: Arc<Mutex<Option<u64>>>,
}

impl BridgeControlState {
    pub fn claim(&self, generation: u64) -> Result<BridgeLeaseClaim, PluginError> {
        if generation == 0 || generation > MAX_REVISION {
            return Err(PluginError::AttachmentRejected);
        }
        let mut active = self
            .active_generation
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?;
        if active.is_some() {
            return Err(PluginError::AttachmentRejected);
        }
        *active = Some(generation);
        Ok(BridgeLeaseClaim {
            active_generation: Arc::clone(&self.active_generation),
            generation,
        })
    }
}

pub struct BridgeLeaseClaim {
    active_generation: Arc<Mutex<Option<u64>>>,
    generation: u64,
}

impl Drop for BridgeLeaseClaim {
    fn drop(&mut self) {
        if let Ok(mut active) = self.active_generation.lock() {
            if *active == Some(self.generation) {
                *active = None;
            }
        }
    }
}

/// Async pipe transport whose PID must come from the kernel handle, not the registration JSON.
pub trait BridgeControlIo: AsyncRead + AsyncWrite + Unpin {
    fn client_process_id(&self) -> Result<u32, PluginError>;
}

pub struct BridgeSession<P> {
    previous_session_state: PreviousSessionStateV2,
    pipe: P,
    generation: u64,
    port: u16,
    capability_digest: String,
    connector_build_id: String,
    contract_digest: String,
    bridge_token: Zeroizing<String>,
    connector_token: Zeroizing<String>,
    _claim: BridgeLeaseClaim,
    _client_process: Option<Arc<BridgeProcessLifetime>>,
    software_instance_id: Option<String>,
}

impl<P> BridgeSession<P> {
    pub fn software_instance_id(&self) -> Option<&str> {
        self.software_instance_id.as_deref()
    }

    #[cfg(test)]
    pub(crate) fn with_test_software_instance_id(mut self, identity: String) -> Self {
        self.software_instance_id = Some(identity);
        self
    }
    pub fn previous_session_state(&self) -> PreviousSessionStateV2 {
        self.previous_session_state
    }
    pub fn generation(&self) -> u64 {
        self.generation
    }

    pub fn port(&self) -> u16 {
        self.port
    }

    pub fn capability_digest(&self) -> &str {
        &self.capability_digest
    }

    pub fn connector_build_id(&self) -> &str {
        &self.connector_build_id
    }

    pub fn contract_digest(&self) -> &str {
        &self.contract_digest
    }

    pub fn bridge_token(&self) -> &str {
        self.bridge_token.as_str()
    }

    pub fn connector_token(&self) -> &str {
        self.connector_token.as_str()
    }
}

impl<P: AsyncRead + Unpin> BridgeSession<P> {
    /// Wait until the authenticated peer closes or sends forbidden post-ready data. This is a
    /// session-lifetime read, not a framed handshake read: an idle Rhino control pipe remains
    /// valid for the full Bridge/Connector generation.
    pub async fn wait_for_disconnect(&mut self) -> Result<(), PluginError> {
        let mut unexpected = [0_u8; 1];
        let read = self
            .pipe
            .read(&mut unexpected)
            .await
            .map_err(|_| PluginError::AttachmentRejected)?;
        if read == 0 {
            Ok(())
        } else {
            Err(PluginError::AttachmentRejected)
        }
    }
}

/// Authenticates a single Rhino connection. The OS peer PID/token/image are inspected before the
/// first read; the signed release and package state are then checked before a generation claim or
/// secret creation. This generic boundary is also exercised with an in-memory async duplex pipe.
pub async fn authenticate_registration<P, I>(
    mut pipe: P,
    expected_process: &BridgeProcessExpectation,
    release: &BridgeReleaseIdentity,
    admission: BridgeAdmissionState,
    generation: u64,
    state: &BridgeControlState,
    inspect_process: I,
) -> Result<BridgeSession<P>, PluginError>
where
    P: BridgeControlIo,
    I: FnOnce(u32) -> Result<BridgeProcessEvidence, PluginError>,
{
    let process_id = pipe.client_process_id()?;
    let evidence = inspect_process(process_id).map_err(|_| PluginError::AttachmentRejected)?;
    validate_process_identity(process_id, expected_process, &evidence)?;
    let process_lifetime = evidence.process_lifetime.clone();
    #[cfg(windows)]
    let software_instance_id = process_lifetime
        .as_ref()
        .map(|lifetime| windows::software_instance_id(lifetime, process_id))
        .transpose()?;
    #[cfg(not(windows))]
    let software_instance_id = None;

    let registration_bytes = read_control_frame(&mut pipe).await?;
    validate_registration(&registration_bytes, release)?;
    validate_admission_state(admission)?;

    let claim = state.claim(generation)?;
    let (bridge_token, connector_token) = create_distinct_tokens()?;
    let lease = serde_json::json!({
        "schemaVersion": 1,
        "kind": "lease",
        "generation": generation,
        "token": bridge_token.as_str(),
        "connectorBuildId": release.connector_build_id,
        "contractDigest": release.contract_digest
    });
    write_control_frame(&mut pipe, &lease).await?;

    let ready = read_control_frame(&mut pipe).await?;
    let (port, capability_digest, previous_session_state) =
        validate_bridge_ready(&ready, generation, &release.capability_digest)?;

    Ok(BridgeSession {
        previous_session_state,
        pipe,
        generation,
        port,
        capability_digest,
        connector_build_id: release.connector_build_id.clone(),
        contract_digest: release.contract_digest.clone(),
        bridge_token,
        connector_token,
        _claim: claim,
        _client_process: process_lifetime,
        software_instance_id,
    })
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct BridgeRegistrationV1 {
    schema_version: u32,
    kind: String,
    protocol: String,
    plugin_id: String,
    bridge_version: String,
    bridge_contract_version: u32,
    rhino_major: u32,
    connector_build_id: String,
    contract_digest: String,
    capability_digest: String,
}

pub fn validate_registration(
    bytes: &[u8],
    expected: &BridgeReleaseIdentity,
) -> Result<(), PluginError> {
    if bytes.is_empty() || bytes.len() > MAX_CONTROL_FRAME_SIZE {
        return Err(PluginError::AttachmentRejected);
    }
    let registration: BridgeRegistrationV1 =
        serde_json::from_slice(bytes).map_err(|_| PluginError::AttachmentRejected)?;
    let bridge_version = semver::Version::parse(&registration.bridge_version)
        .map_err(|_| PluginError::AttachmentRejected)?;
    if registration.schema_version != 1
        || registration.kind != "register"
        || registration.protocol != CONTROL_PROTOCOL
        || registration.plugin_id != expected.plugin_id.hyphenated().to_string()
        || registration.plugin_id != BRIDGE_PLUGIN_ID
        || registration.bridge_contract_version != expected.contract_version
        || registration.rhino_major != 8
        || bridge_version != expected.bridge_version
        || !bridge_version.pre.is_empty()
        || !bridge_version.build.is_empty()
        || registration.connector_build_id != expected.connector_build_id
        || !valid_digest(&registration.connector_build_id)
        || registration.contract_digest != expected.contract_digest
        || registration.capability_digest != expected.capability_digest
        || !valid_digest(&registration.contract_digest)
        || !valid_digest(&registration.capability_digest)
    {
        return Err(PluginError::AttachmentRejected);
    }
    Ok(())
}

/// Native executor evidence, never an engineering result or replay permission.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum PreviousSessionStateV2 {
    Quiescent,
    Unknown,
}

#[derive(Deserialize, Serialize, JsonSchema)]
enum BridgeReadyKindV2 {
    #[serde(rename = "bridgeReady")]
    BridgeReady,
}

/// Host-owned private control schema, exported for native producer validation.
#[derive(Deserialize, Serialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct BridgeReadyV2 {
    #[schemars(range(min = 2, max = 2))]
    schema_version: u32,
    kind: BridgeReadyKindV2,
    #[schemars(range(min = 1, max = MAX_REVISION))]
    generation: u64,
    #[schemars(range(min = 1, max = 65535))]
    port: u16,
    #[schemars(length(min = 71, max = 71), regex(pattern = r"^sha256:[0-9a-f]{64}$"))]
    capability_digest: String,
    previous_session_state: PreviousSessionStateV2,
}

pub fn validate_bridge_ready(
    bytes: &[u8],
    expected_generation: u64,
    expected_capability_digest: &str,
) -> Result<(u16, String, PreviousSessionStateV2), PluginError> {
    if bytes.is_empty() || bytes.len() > MAX_CONTROL_FRAME_SIZE {
        return Err(PluginError::AttachmentRejected);
    }
    let ready: BridgeReadyV2 =
        serde_json::from_slice(bytes).map_err(|_| PluginError::AttachmentRejected)?;
    if ready.schema_version != 2
        || ready.generation != expected_generation
        || ready.port == 0
        || ready.capability_digest != expected_capability_digest
        || !valid_digest(&ready.capability_digest)
    {
        return Err(PluginError::AttachmentRejected);
    }
    Ok((
        ready.port,
        ready.capability_digest,
        ready.previous_session_state,
    ))
}

async fn read_control_frame<R: AsyncRead + Unpin>(reader: &mut R) -> Result<Vec<u8>, PluginError> {
    let mut length_bytes = [0_u8; 4];
    tokio::time::timeout(FRAME_DEADLINE, reader.read_exact(&mut length_bytes))
        .await
        .map_err(|_| PluginError::AttachmentRejected)?
        .map_err(|_| PluginError::AttachmentRejected)?;
    let length = u32::from_be_bytes(length_bytes) as usize;
    if length == 0 || length > MAX_CONTROL_FRAME_SIZE {
        return Err(PluginError::AttachmentRejected);
    }
    let mut bytes = vec![0_u8; length];
    tokio::time::timeout(FRAME_DEADLINE, reader.read_exact(&mut bytes))
        .await
        .map_err(|_| PluginError::AttachmentRejected)?
        .map_err(|_| PluginError::AttachmentRejected)?;
    Ok(bytes)
}

async fn write_control_frame<W: AsyncWrite + Unpin>(
    writer: &mut W,
    value: &serde_json::Value,
) -> Result<(), PluginError> {
    let bytes = serde_json::to_vec(value).map_err(|_| PluginError::AttachmentRejected)?;
    if bytes.is_empty() || bytes.len() > MAX_CONTROL_FRAME_SIZE {
        return Err(PluginError::AttachmentRejected);
    }
    let length = u32::try_from(bytes.len()).map_err(|_| PluginError::AttachmentRejected)?;
    tokio::time::timeout(FRAME_DEADLINE, async {
        writer.write_all(&length.to_be_bytes()).await?;
        writer.write_all(&bytes).await?;
        writer.flush().await
    })
    .await
    .map_err(|_| PluginError::AttachmentRejected)?
    .map_err(|_| PluginError::AttachmentRejected)
}

fn create_distinct_tokens() -> Result<(Zeroizing<String>, Zeroizing<String>), PluginError> {
    fn token() -> Result<Zeroizing<String>, PluginError> {
        let mut bytes = [0_u8; 32];
        getrandom::fill(&mut bytes).map_err(|_| PluginError::StorageUnavailable)?;
        let mut encoded = String::with_capacity(64);
        for byte in bytes {
            use std::fmt::Write as _;
            write!(&mut encoded, "{byte:02x}").map_err(|_| PluginError::StorageUnavailable)?;
        }
        Ok(Zeroizing::new(encoded))
    }

    let bridge = token()?;
    let connector = token()?;
    if bridge == connector {
        return Err(PluginError::StorageUnavailable);
    }
    Ok((bridge, connector))
}

pub struct BridgeProcessLifetime {
    #[cfg(windows)]
    _handle: std::os::windows::io::OwnedHandle,
}

#[cfg(windows)]
mod windows {
    use super::*;
    use std::{
        ffi::OsString,
        mem::{size_of, zeroed},
        os::windows::{
            ffi::OsStringExt,
            io::{AsRawHandle, FromRawHandle, OwnedHandle},
        },
        ptr::null_mut,
        slice,
    };
    use tokio::net::windows::named_pipe::{NamedPipeServer, ServerOptions};
    use windows_sys::Win32::{
        Foundation::{
            CloseHandle, LocalFree, FILETIME, HANDLE, INVALID_HANDLE_VALUE, WAIT_TIMEOUT,
        },
        Security::Authorization::{
            ConvertSidToStringSidW, ConvertStringSecurityDescriptorToSecurityDescriptorW,
            GetSecurityInfo, SE_KERNEL_OBJECT,
        },
        Security::{
            AclSizeInformation, GetAce, GetAclInformation, GetSecurityDescriptorControl,
            GetSecurityDescriptorDacl, GetTokenInformation, TokenElevation, TokenGroups, TokenUser,
            ACCESS_ALLOWED_ACE, ACE_HEADER, ACL_SIZE_INFORMATION, INHERITED_ACE, SE_DACL_PRESENT,
            SE_DACL_PROTECTED, SID_AND_ATTRIBUTES, TOKEN_ELEVATION, TOKEN_GROUPS, TOKEN_QUERY,
            TOKEN_USER,
        },
        Storage::FileSystem::{FILE_FLAG_OVERLAPPED, FILE_GENERIC_READ, FILE_GENERIC_WRITE},
        System::{
            Pipes::{GetNamedPipeClientProcessId, GetNamedPipeInfo, PIPE_REJECT_REMOTE_CLIENTS},
            Threading::{
                GetCurrentProcess, GetProcessTimes, OpenProcess, OpenProcessToken,
                QueryFullProcessImageNameW, WaitForSingleObject, PROCESS_QUERY_LIMITED_INFORMATION,
                PROCESS_SYNCHRONIZE,
            },
        },
    };

    const TOKEN_LOGON_ID: u32 = 0xC000_0000;
    const TOKEN_BUFFER_LIMIT: usize = 1024 * 1024;

    pub(super) fn software_instance_id(
        lifetime: &BridgeProcessLifetime,
        process_id: u32,
    ) -> Result<String, PluginError> {
        let mut created: FILETIME = unsafe { zeroed() };
        let mut exited: FILETIME = unsafe { zeroed() };
        let mut kernel: FILETIME = unsafe { zeroed() };
        let mut user: FILETIME = unsafe { zeroed() };
        let handle = lifetime._handle.as_raw_handle().cast();
        if unsafe { GetProcessTimes(handle, &mut created, &mut exited, &mut kernel, &mut user) }
            == 0
        {
            return Err(PluginError::AttachmentRejected);
        }
        let ticks = (u64::from(created.dwHighDateTime) << 32) | u64::from(created.dwLowDateTime);
        super::super::super::host::native_peer::software_instance_id("Rhino.exe", process_id, ticks)
    }

    struct OwnedWinHandle(HANDLE);

    impl OwnedWinHandle {
        fn new(handle: HANDLE) -> Result<Self, PluginError> {
            if handle.is_null() || handle == INVALID_HANDLE_VALUE {
                Err(PluginError::AttachmentRejected)
            } else {
                Ok(Self(handle))
            }
        }

        fn raw(&self) -> HANDLE {
            self.0
        }

        fn into_owned(mut self) -> OwnedHandle {
            let raw = self.0;
            self.0 = null_mut();
            unsafe { OwnedHandle::from_raw_handle(raw.cast()) }
        }
    }

    impl Drop for OwnedWinHandle {
        fn drop(&mut self) {
            if !self.0.is_null() && self.0 != INVALID_HANDLE_VALUE {
                unsafe {
                    CloseHandle(self.0);
                }
            }
        }
    }

    struct LocalAllocation(*mut core::ffi::c_void);

    impl Drop for LocalAllocation {
        fn drop(&mut self) {
            if !self.0.is_null() {
                unsafe {
                    LocalFree(self.0);
                }
            }
        }
    }

    pub struct ControlPipeServer {
        server: NamedPipeServer,
        rejects_remote_clients: bool,
    }

    impl ControlPipeServer {
        pub async fn connect(&mut self) -> std::io::Result<()> {
            self.server.connect().await
        }

        pub fn client_process_id(&self) -> std::io::Result<u32> {
            pipe_client_process_id(self.server.as_raw_handle().cast())
                .map_err(|_| std::io::Error::last_os_error())
        }
    }

    impl BridgeControlIo for ControlPipeServer {
        fn client_process_id(&self) -> Result<u32, PluginError> {
            pipe_client_process_id(self.server.as_raw_handle().cast())
        }
    }

    impl AsyncRead for ControlPipeServer {
        fn poll_read(
            mut self: std::pin::Pin<&mut Self>,
            context: &mut std::task::Context<'_>,
            buffer: &mut tokio::io::ReadBuf<'_>,
        ) -> std::task::Poll<std::io::Result<()>> {
            std::pin::Pin::new(&mut self.server).poll_read(context, buffer)
        }
    }

    impl AsyncWrite for ControlPipeServer {
        fn poll_write(
            mut self: std::pin::Pin<&mut Self>,
            context: &mut std::task::Context<'_>,
            bytes: &[u8],
        ) -> std::task::Poll<std::io::Result<usize>> {
            std::pin::Pin::new(&mut self.server).poll_write(context, bytes)
        }

        fn poll_flush(
            mut self: std::pin::Pin<&mut Self>,
            context: &mut std::task::Context<'_>,
        ) -> std::task::Poll<std::io::Result<()>> {
            std::pin::Pin::new(&mut self.server).poll_flush(context)
        }

        fn poll_shutdown(
            mut self: std::pin::Pin<&mut Self>,
            context: &mut std::task::Context<'_>,
        ) -> std::task::Poll<std::io::Result<()>> {
            std::pin::Pin::new(&mut self.server).poll_shutdown(context)
        }
    }

    pub fn create_control_pipe_server() -> Result<ControlPipeServer, PluginError> {
        let logon_sid = current_logon_sid()?;
        let descriptor_text = format!("D:P(A;;GRGW;;;{logon_sid})(A;;GRGW;;;SY)");
        let descriptor_text = descriptor_text
            .encode_utf16()
            .chain(Some(0))
            .collect::<Vec<_>>();
        let mut descriptor = null_mut();
        let mut descriptor_size = 0;
        let converted = unsafe {
            ConvertStringSecurityDescriptorToSecurityDescriptorW(
                descriptor_text.as_ptr(),
                1,
                &mut descriptor,
                &mut descriptor_size,
            )
        };
        if converted == 0 || descriptor.is_null() || descriptor_size == 0 {
            return Err(PluginError::StorageUnavailable);
        }
        let descriptor = LocalAllocation(descriptor);
        let mut attributes = windows_sys::Win32::Security::SECURITY_ATTRIBUTES {
            nLength: size_of::<windows_sys::Win32::Security::SECURITY_ATTRIBUTES>() as u32,
            lpSecurityDescriptor: descriptor.0,
            bInheritHandle: 0,
        };
        let mut options = ServerOptions::new();
        options
            .first_pipe_instance(true)
            .max_instances(1)
            .in_buffer_size((MAX_CONTROL_FRAME_SIZE + 4) as u32)
            .out_buffer_size((MAX_CONTROL_FRAME_SIZE + 4) as u32)
            .reject_remote_clients(true);
        let server = unsafe {
            options.create_with_security_attributes_raw(
                CONTROL_PIPE_PATH,
                (&mut attributes as *mut windows_sys::Win32::Security::SECURITY_ATTRIBUTES).cast(),
            )
        }
        .map_err(|_| PluginError::StorageUnavailable)?;
        Ok(ControlPipeServer {
            server,
            rejects_remote_clients: true,
        })
    }

    pub fn validate_control_pipe_acl(server: &ControlPipeServer) -> Result<(), PluginError> {
        if !server.rejects_remote_clients {
            return Err(PluginError::AttachmentRejected);
        }
        let handle = server.server.as_raw_handle().cast::<core::ffi::c_void>();
        let mut descriptor = null_mut();
        let mut dacl = null_mut();
        let status = unsafe {
            GetSecurityInfo(
                handle,
                SE_KERNEL_OBJECT,
                windows_sys::Win32::Security::DACL_SECURITY_INFORMATION,
                null_mut(),
                null_mut(),
                &mut dacl,
                null_mut(),
                &mut descriptor,
            )
        };
        if status != 0 || descriptor.is_null() || dacl.is_null() {
            if !descriptor.is_null() {
                unsafe {
                    LocalFree(descriptor);
                }
            }
            return Err(PluginError::AttachmentRejected);
        }
        let descriptor = LocalAllocation(descriptor);

        let mut control = 0_u16;
        let mut revision = 0_u32;
        let mut present = 0;
        let mut defaulted = 0;
        let valid = unsafe {
            GetSecurityDescriptorControl(descriptor.0, &mut control, &mut revision) != 0
                && control & SE_DACL_PRESENT != 0
                && control & SE_DACL_PROTECTED != 0
                && GetSecurityDescriptorDacl(descriptor.0, &mut present, &mut dacl, &mut defaulted)
                    != 0
                && present != 0
                && !dacl.is_null()
        };
        if !valid {
            return Err(PluginError::AttachmentRejected);
        }

        let mut info: ACL_SIZE_INFORMATION = unsafe { zeroed() };
        if unsafe {
            GetAclInformation(
                dacl,
                (&mut info as *mut ACL_SIZE_INFORMATION).cast(),
                size_of::<ACL_SIZE_INFORMATION>() as u32,
                AclSizeInformation,
            )
        } == 0
            || info.AceCount != 2
        {
            return Err(PluginError::AttachmentRejected);
        }

        let mut sids = Vec::with_capacity(2);
        for index in 0..info.AceCount {
            let mut ace_pointer = null_mut();
            if unsafe { GetAce(dacl, index, &mut ace_pointer) } == 0 || ace_pointer.is_null() {
                return Err(PluginError::AttachmentRejected);
            }
            let header = unsafe { &*ace_pointer.cast::<ACE_HEADER>() };
            if header.AceType != 0 || header.AceFlags & (INHERITED_ACE as u8) != 0 {
                return Err(PluginError::AttachmentRejected);
            }
            let ace = unsafe { &*ace_pointer.cast::<ACCESS_ALLOWED_ACE>() };
            if ace.Mask != (FILE_GENERIC_READ | FILE_GENERIC_WRITE) {
                return Err(PluginError::AttachmentRejected);
            }
            let sid = (&ace.SidStart as *const u32).cast_mut().cast();
            sids.push(sid_to_string(sid)?);
        }
        sids.sort();
        let mut expected = [current_logon_sid()?, "S-1-5-18".to_owned()];
        expected.sort();
        if sids != expected {
            return Err(PluginError::AttachmentRejected);
        }

        let mut flags = 0;
        let mut max_instances = 0;
        if unsafe {
            GetNamedPipeInfo(
                handle,
                &mut flags,
                null_mut(),
                null_mut(),
                &mut max_instances,
            )
        } == 0
            || max_instances != 1
        {
            return Err(PluginError::AttachmentRejected);
        }
        // Tokio opens the pipe with FILE_FLAG_OVERLAPPED and sets PIPE_REJECT_REMOTE_CLIENTS.
        // Both options are fixed in the only constructor above; Win32 does not expose a query
        // operation for either creation flag after the handle has been created.
        let _ = FILE_FLAG_OVERLAPPED | PIPE_REJECT_REMOTE_CLIENTS;
        Ok(())
    }

    pub fn inspect_process(process_id: u32) -> Result<BridgeProcessEvidence, PluginError> {
        let process = open_process(process_id)?;
        let image_path = process_image_path(process.raw())?;
        let canonical_image = image_path
            .canonicalize()
            .map_err(|_| PluginError::AttachmentRejected)?;
        let token = open_process_token(process.raw())?;
        let user_sid = token_user_sid(token.raw())?;
        let elevated = token_elevation(token.raw())?;
        let (file_version, architecture, executable_digest) =
            super::super::software::running_image_identity(&canonical_image)
                .ok_or(PluginError::AttachmentRejected)?;
        let is_alive = unsafe { WaitForSingleObject(process.raw(), 0) } == WAIT_TIMEOUT;
        if !is_alive {
            return Err(PluginError::AttachmentRejected);
        }
        let process_lifetime = Arc::new(BridgeProcessLifetime {
            _handle: process.into_owned(),
        });
        Ok(BridgeProcessEvidence {
            process_id,
            user_sid,
            elevated,
            image_path: canonical_image,
            file_version,
            architecture,
            executable_digest,
            is_alive,
            process_lifetime: Some(process_lifetime),
        })
    }

    fn pipe_client_process_id(handle: HANDLE) -> Result<u32, PluginError> {
        let mut process_id = 0_u32;
        if unsafe { GetNamedPipeClientProcessId(handle, &mut process_id) } == 0 || process_id == 0 {
            Err(PluginError::AttachmentRejected)
        } else {
            Ok(process_id)
        }
    }

    pub fn current_process_principal() -> Result<(String, bool), PluginError> {
        let token = open_process_token(unsafe { GetCurrentProcess() })?;
        Ok((token_user_sid(token.raw())?, token_elevation(token.raw())?))
    }

    fn current_logon_sid() -> Result<String, PluginError> {
        let token = open_process_token(unsafe { GetCurrentProcess() })?;
        let buffer = token_information(token.raw(), TokenGroups)?;
        let groups = buffer.as_ptr().cast::<TOKEN_GROUPS>();
        let group_count = unsafe { (*groups).GroupCount as usize };
        let group_offset = std::mem::offset_of!(TOKEN_GROUPS, Groups);
        let returned_length = token_information_length(token.raw(), TokenGroups)?;
        if group_offset > returned_length
            || group_count > (returned_length - group_offset) / size_of::<SID_AND_ATTRIBUTES>()
        {
            return Err(PluginError::AttachmentRejected);
        }
        let first = unsafe { (*groups).Groups.as_ptr() };
        for index in 0..group_count {
            let group = unsafe { &*first.add(index) };
            if group.Attributes & TOKEN_LOGON_ID == TOKEN_LOGON_ID && !group.Sid.is_null() {
                return sid_to_string(group.Sid);
            }
        }
        Err(PluginError::AttachmentRejected)
    }

    fn token_user_sid(token: HANDLE) -> Result<String, PluginError> {
        let buffer = token_information(token, TokenUser)?;
        let user = buffer.as_ptr().cast::<TOKEN_USER>();
        let sid = unsafe { (*user).User.Sid };
        if sid.is_null() {
            return Err(PluginError::AttachmentRejected);
        }
        sid_to_string(sid)
    }

    fn token_elevation(token: HANDLE) -> Result<bool, PluginError> {
        let mut elevation: TOKEN_ELEVATION = unsafe { zeroed() };
        let mut returned = 0;
        if unsafe {
            GetTokenInformation(
                token,
                TokenElevation,
                (&mut elevation as *mut TOKEN_ELEVATION).cast(),
                size_of::<TOKEN_ELEVATION>() as u32,
                &mut returned,
            )
        } == 0
            || returned < size_of::<TOKEN_ELEVATION>() as u32
        {
            return Err(PluginError::AttachmentRejected);
        }
        Ok(elevation.TokenIsElevated != 0)
    }

    fn token_information(token: HANDLE, class: i32) -> Result<Vec<usize>, PluginError> {
        let length = token_information_length(token, class)?;
        if length == 0 || length > TOKEN_BUFFER_LIMIT {
            return Err(PluginError::AttachmentRejected);
        }
        let words = length.div_ceil(size_of::<usize>());
        let mut buffer = vec![0_usize; words];
        let mut returned = 0;
        if unsafe {
            GetTokenInformation(
                token,
                class,
                buffer.as_mut_ptr().cast(),
                length as u32,
                &mut returned,
            )
        } == 0
            || returned as usize > length
        {
            return Err(PluginError::AttachmentRejected);
        }
        Ok(buffer)
    }

    fn token_information_length(token: HANDLE, class: i32) -> Result<usize, PluginError> {
        let mut required = 0_u32;
        unsafe {
            GetTokenInformation(token, class, null_mut(), 0, &mut required);
        }
        if required == 0 || required as usize > TOKEN_BUFFER_LIMIT {
            Err(PluginError::AttachmentRejected)
        } else {
            Ok(required as usize)
        }
    }

    fn open_process(process_id: u32) -> Result<OwnedWinHandle, PluginError> {
        if process_id == 0 {
            return Err(PluginError::AttachmentRejected);
        }
        OwnedWinHandle::new(unsafe {
            OpenProcess(
                PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SYNCHRONIZE,
                0,
                process_id,
            )
        })
    }

    fn open_process_token(process: HANDLE) -> Result<OwnedWinHandle, PluginError> {
        let mut token = null_mut();
        if unsafe { OpenProcessToken(process, TOKEN_QUERY, &mut token) } == 0 {
            return Err(PluginError::AttachmentRejected);
        }
        OwnedWinHandle::new(token)
    }

    fn process_image_path(process: HANDLE) -> Result<PathBuf, PluginError> {
        let mut buffer = vec![0_u16; 32_768];
        let mut length = buffer.len() as u32;
        if unsafe { QueryFullProcessImageNameW(process, 0, buffer.as_mut_ptr(), &mut length) } == 0
            || length == 0
            || length as usize > buffer.len()
        {
            return Err(PluginError::AttachmentRejected);
        }
        Ok(PathBuf::from(OsString::from_wide(
            &buffer[..length as usize],
        )))
    }

    fn sid_to_string(sid: windows_sys::Win32::Security::PSID) -> Result<String, PluginError> {
        let mut text = null_mut();
        if unsafe { ConvertSidToStringSidW(sid, &mut text) } == 0 || text.is_null() {
            return Err(PluginError::AttachmentRejected);
        }
        let allocation = LocalAllocation(text.cast());
        let mut length = 0;
        while length < 184 && unsafe { *text.add(length) } != 0 {
            length += 1;
        }
        if length == 0 || length == 184 {
            return Err(PluginError::AttachmentRejected);
        }
        let sid = String::from_utf16(unsafe { slice::from_raw_parts(text, length) })
            .map_err(|_| PluginError::AttachmentRejected)?;
        drop(allocation);
        Ok(sid)
    }
}

#[cfg(windows)]
pub use windows::{
    create_control_pipe_server, inspect_process, validate_control_pipe_acl, ControlPipeServer,
};

#[cfg(test)]
mod readiness_tests {
    use super::*;

    struct OfflineOnly;

    impl jsonschema::Retrieve for OfflineOnly {
        fn retrieve(
            &self,
            _: &jsonschema::Uri<String>,
        ) -> Result<serde_json::Value, Box<dyn std::error::Error + Send + Sync>> {
            Err("externalSchemaRejected".into())
        }
    }

    fn ready_schema_validator() -> jsonschema::Validator {
        let schema = serde_json::to_value(schemars::schema_for!(BridgeReadyV2)).unwrap();
        jsonschema::options()
            .with_retriever(OfflineOnly)
            .build(&schema)
            .expect("typed ready schema must compile offline")
    }

    fn ready_value() -> serde_json::Value {
        serde_json::json!({
            "schemaVersion": 2,
            "kind": "bridgeReady",
            "generation": 9,
            "port": 45001,
            "capabilityDigest": format!("sha256:{}", "a".repeat(64)),
            "previousSessionState": "quiescent",
        })
    }

    #[test]
    fn generated_ready_schema_accepts_runtime_ready_shapes() {
        let validator = ready_schema_validator();
        for state in ["quiescent", "unknown"] {
            let mut value = ready_value();
            value["previousSessionState"] = serde_json::json!(state);
            let digest = value["capabilityDigest"].as_str().unwrap();
            assert!(validate_bridge_ready(&serde_json::to_vec(&value).unwrap(), 9, digest).is_ok());
            assert!(
                validator.is_valid(&value),
                "valid runtime shape rejected: {state}"
            );
        }
    }

    #[test]
    fn generated_ready_schema_rejects_wrong_message_kind() {
        let validator = ready_schema_validator();
        for kind in ["", "lease", "bridgeReady ", "BridgeReady"] {
            let mut value = ready_value();
            value["kind"] = serde_json::json!(kind);
            let digest = value["capabilityDigest"].as_str().unwrap();
            assert!(
                validate_bridge_ready(&serde_json::to_vec(&value).unwrap(), 9, digest).is_err()
            );
            assert!(
                !validator.is_valid(&value),
                "schema accepted invalid kind: {kind:?}"
            );
        }
    }

    #[test]
    fn generated_ready_schema_rejects_malformed_capability_digests() {
        let validator = ready_schema_validator();
        for digest in [
            String::new(),
            format!("sha256:{}", "a".repeat(63)),
            format!("sha256:{}", "a".repeat(65)),
            format!("sha256:{}", "A".repeat(64)),
            format!("sha256:{}", "g".repeat(64)),
            format!("SHA256:{}", "a".repeat(64)),
            format!("sha256:{}\n", "a".repeat(64)),
        ] {
            let mut value = ready_value();
            value["capabilityDigest"] = serde_json::json!(digest);
            // Match the expected value deliberately, so rejection proves digest syntax validation.
            assert!(
                validate_bridge_ready(&serde_json::to_vec(&value).unwrap(), 9, &digest).is_err()
            );
            assert!(
                !validator.is_valid(&value),
                "schema accepted invalid digest: {digest:?}"
            );
        }
    }

    #[test]
    fn generated_ready_schema_rejects_wrong_version_state_and_extra_fields() {
        let validator = ready_schema_validator();
        for (field, invalid) in [
            ("schemaVersion", serde_json::json!(1)),
            ("schemaVersion", serde_json::json!(3)),
            ("schemaVersion", serde_json::json!("2")),
            ("previousSessionState", serde_json::Value::Null),
            ("previousSessionState", serde_json::json!(true)),
            ("previousSessionState", serde_json::json!("idle")),
            ("unexpected", serde_json::json!(true)),
        ] {
            let mut value = ready_value();
            value[field] = invalid;
            let digest = value["capabilityDigest"].as_str().unwrap();
            assert!(
                validate_bridge_ready(&serde_json::to_vec(&value).unwrap(), 9, digest).is_err()
            );
            assert!(
                !validator.is_valid(&value),
                "schema accepted invalid field: {field}"
            );
        }
        let mut missing = ready_value();
        missing
            .as_object_mut()
            .unwrap()
            .remove("previousSessionState");
        assert!(!validator.is_valid(&missing));
    }

    #[test]
    fn native_ready_carries_explicit_previous_session_evidence() {
        let digest = format!("sha256:{}", "a".repeat(64));
        for status in ["quiescent", "unknown"] {
            let value = serde_json::json!({"schemaVersion":2,"kind":"bridgeReady",
                "generation":9,"port":45001,"capabilityDigest":digest,
                "previousSessionState":status});
            assert!(validate_bridge_ready(&serde_json::to_vec(&value).unwrap(),9,&digest).is_ok(),
                "authenticated readiness must preserve explicit {status} evidence without inventing idle");
            for invalid in [
                serde_json::Value::Null,
                serde_json::json!(true),
                serde_json::json!("idle"),
            ] {
                let mut wrong = value.clone();
                wrong["previousSessionState"] = invalid;
                assert!(
                    validate_bridge_ready(&serde_json::to_vec(&wrong).unwrap(), 9, &digest)
                        .is_err()
                );
            }
            let mut absent = value;
            absent
                .as_object_mut()
                .unwrap()
                .remove("previousSessionState");
            assert!(
                validate_bridge_ready(&serde_json::to_vec(&absent).unwrap(), 9, &digest).is_err()
            );
        }
    }
}
