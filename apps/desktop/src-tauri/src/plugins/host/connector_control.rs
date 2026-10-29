//! Bounded control messages for a managed connector.

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use uuid::Uuid;
use zeroize::Zeroize;

use super::types::{valid_connector_id, valid_digest, valid_domain_id, PluginError, MAX_REVISION};

pub const CONTROL_FRAME_LIMIT: usize = 16 * 1024;
pub const CONNECTION_DEADLINE_MS: u32 = 15_000;
pub const BOOTSTRAP_FRAME_LIMIT: usize = 64 * 1024;

#[derive(Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(transparent)]
pub struct PrivateText(String);

impl std::fmt::Debug for PrivateText {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("[REDACTED]")
    }
}

impl PrivateText {
    pub fn new(value: String) -> Self {
        Self(value)
    }
}

impl Drop for PrivateText {
    fn drop(&mut self) {
        self.0.zeroize();
    }
}

#[derive(Clone, Copy, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum ConnectorBootstrapModeV3 {
    Metadata,
    Runtime,
}

#[derive(Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConnectorBindV3 {
    #[schemars(regex(pattern = "^127\\.0\\.0\\.1$"))]
    pub host: String,
    #[schemars(range(min = 1024, max = 65535))]
    pub port: u16,
    #[schemars(regex(pattern = "^/mcp$"))]
    pub path: String,
}

#[derive(Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConnectorBootstrapSecretV3 {
    pub field_id: String,
    #[schemars(with = "String", length(min = 1, max = 4096))]
    pub value: PrivateText,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConnectorBootstrapNativePeerV3 {
    #[schemars(regex(pattern = "^127\\.0\\.0\\.1$"))]
    pub host: String,
    #[schemars(range(min = 1024, max = 65535))]
    pub port: u16,
    #[schemars(with = "String", length(min = 32, max = 512))]
    pub token: PrivateText,
    #[schemars(range(min = 1, max = 9007199254740991_u64))]
    pub generation: u64,
    #[schemars(regex(pattern = "^sha256:[a-f0-9]{64}$"))]
    pub connector_build_id: String,
    #[schemars(regex(pattern = "^sha256:[a-f0-9]{64}$"))]
    pub contract_digest: String,
    #[schemars(regex(pattern = "^si_[a-zA-Z0-9_-]{1,128}$"))]
    pub software_instance_id: String,
}

#[derive(Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConnectorBootstrapV3 {
    #[schemars(range(min = 3, max = 3))]
    pub schema_version: u32,
    pub binding: ConnectionBindingV1,
    pub mode: ConnectorBootstrapModeV3,
    pub bind: ConnectorBindV3,
    #[schemars(with = "String", length(min = 32, max = 512))]
    pub bearer_token: PrivateText,
    #[schemars(regex(pattern = "^sha256:[a-f0-9]{64}$"))]
    pub connector_build_id: String,
    pub configuration: serde_json::Value,
    pub secrets: Vec<ConnectorBootstrapSecretV3>,
    #[schemars(with = "Option<String>")]
    pub data_directory: Option<PrivateText>,
    pub native_peer: Option<ConnectorBootstrapNativePeerV3>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum ConnectorReadyKindV3 {
    Ready,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConnectorReadyV3 {
    #[schemars(range(min = 3, max = 3))]
    pub schema_version: u32,
    pub kind: ConnectorReadyKindV3,
    pub binding: ConnectionBindingV1,
    #[schemars(regex(pattern = "^sha256:[a-f0-9]{64}$"))]
    pub connector_build_id: String,
    #[schemars(range(min = 1024, max = 65535))]
    pub port: u16,
}

pub fn decode_ready_frame(
    frame: &[u8],
    binding: &ConnectionBindingV1,
    build_id: &str,
    port: u16,
) -> Result<ConnectorReadyV3, PluginError> {
    if frame.is_empty() || frame.len() > CONTROL_FRAME_LIMIT {
        return Err(PluginError::InvalidContract);
    }
    let value: ConnectorReadyV3 =
        serde_json::from_slice(frame).map_err(|_| PluginError::InvalidContract)?;
    if value.schema_version != 3
        || !value.binding.valid()
        || value.binding != *binding
        || !valid_digest(&value.connector_build_id)
        || value.connector_build_id != build_id
        || value.port < 1024
        || value.port != port
    {
        return Err(PluginError::InvalidContract);
    }
    Ok(value)
}

fn valid_token(value: &str) -> bool {
    (32..=512).contains(&value.len())
        && value
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-'))
}

fn valid_software_instance(value: &str) -> bool {
    value.strip_prefix("si_").is_some_and(|suffix| {
        !suffix.is_empty()
            && suffix.len() <= 128
            && suffix
                .bytes()
                .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'-'))
    })
}

fn valid_native_peer(peer: &ConnectorBootstrapNativePeerV3) -> bool {
    peer.host == "127.0.0.1"
        && peer.port >= 1024
        && (1..=MAX_REVISION).contains(&peer.generation)
        && valid_digest(&peer.connector_build_id)
        && valid_digest(&peer.contract_digest)
        && valid_token(&peer.token.0)
        && valid_software_instance(&peer.software_instance_id)
}

struct UniqueJson;

impl<'de> Deserialize<'de> for UniqueJson {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        struct Visitor;
        impl<'de> serde::de::Visitor<'de> for Visitor {
            type Value = UniqueJson;
            fn expecting(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                formatter.write_str("JSON without duplicate object members")
            }
            fn visit_bool<E: serde::de::Error>(self, _: bool) -> Result<Self::Value, E> {
                Ok(UniqueJson)
            }
            fn visit_i64<E: serde::de::Error>(self, _: i64) -> Result<Self::Value, E> {
                Ok(UniqueJson)
            }
            fn visit_u64<E: serde::de::Error>(self, _: u64) -> Result<Self::Value, E> {
                Ok(UniqueJson)
            }
            fn visit_f64<E: serde::de::Error>(self, value: f64) -> Result<Self::Value, E> {
                if value.is_finite() {
                    Ok(UniqueJson)
                } else {
                    Err(E::custom("invalid number"))
                }
            }
            fn visit_str<E: serde::de::Error>(self, _: &str) -> Result<Self::Value, E> {
                Ok(UniqueJson)
            }
            fn visit_string<E: serde::de::Error>(self, _: String) -> Result<Self::Value, E> {
                Ok(UniqueJson)
            }
            fn visit_unit<E: serde::de::Error>(self) -> Result<Self::Value, E> {
                Ok(UniqueJson)
            }
            fn visit_seq<A: serde::de::SeqAccess<'de>>(
                self,
                mut seq: A,
            ) -> Result<Self::Value, A::Error> {
                while seq.next_element::<UniqueJson>()?.is_some() {}
                Ok(UniqueJson)
            }
            fn visit_map<A: serde::de::MapAccess<'de>>(
                self,
                mut map: A,
            ) -> Result<Self::Value, A::Error> {
                let mut names = std::collections::HashSet::new();
                while let Some(name) = map.next_key::<String>()? {
                    if !names.insert(name) {
                        return Err(serde::de::Error::custom("duplicate member"));
                    }
                    map.next_value::<UniqueJson>()?;
                }
                Ok(UniqueJson)
            }
        }
        deserializer.deserialize_any(Visitor)
    }
}

pub fn decode_bootstrap_frame(frame: &[u8]) -> Result<ConnectorBootstrapV3, PluginError> {
    if frame.is_empty() || frame.len() > BOOTSTRAP_FRAME_LIMIT {
        return Err(PluginError::InvalidContract);
    }
    serde_json::from_slice::<UniqueJson>(frame).map_err(|_| PluginError::InvalidContract)?;
    let value: ConnectorBootstrapV3 =
        serde_json::from_slice(frame).map_err(|_| PluginError::InvalidContract)?;
    let peer_valid = value.native_peer.as_ref().is_none_or(|peer| {
        valid_native_peer(peer)
            && peer.port != value.bind.port
            && peer.token.0 != value.bearer_token.0
    });
    let mut secret_fields = std::collections::HashSet::new();
    let secrets_valid = value.secrets.iter().all(|secret| {
        valid_domain_id(&secret.field_id)
            && secret_fields.insert(secret.field_id.as_str())
            && !secret.value.0.is_empty()
            && secret.value.0.len() <= 4096
            && !secret.value.0.chars().any(char::is_control)
            && secret.value.0 != value.bearer_token.0
    });
    if value.schema_version != 3
        || !value.binding.valid()
        || value.bind.host != "127.0.0.1"
        || value.bind.port < 1024
        || value.bind.path != "/mcp"
        || !valid_token(&value.bearer_token.0)
        || !valid_digest(&value.connector_build_id)
        || !value.configuration.is_object()
        || !peer_valid
        || !secrets_valid
        || (matches!(value.mode, ConnectorBootstrapModeV3::Metadata)
            && (!value.secrets.is_empty()
                || value.native_peer.is_some()
                || value.data_directory.is_some()))
        || value.data_directory.as_ref().is_some_and(|path| {
            path.0.is_empty() || path.0.len() > 32767 || path.0.chars().any(char::is_control)
        })
    {
        return Err(PluginError::InvalidContract);
    }
    Ok(value)
}

pub fn encode_bootstrap_frame(
    value: &ConnectorBootstrapV3,
) -> Result<zeroize::Zeroizing<Vec<u8>>, PluginError> {
    let frame = zeroize::Zeroizing::new(
        serde_json::to_vec(value).map_err(|_| PluginError::InvalidContract)?,
    );
    decode_bootstrap_frame(&frame)?;
    Ok(frame)
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConnectionBindingV1 {
    #[schemars(
        length(min = 1, max = 128),
        regex(pattern = "^(?!.*\\.\\.)[a-z](?:[a-z0-9_.-]*[a-z0-9])?$")
    )]
    pub package_id: String,
    #[schemars(regex(pattern = "^sha256:[a-f0-9]{64}$"))]
    pub release_digest: String,
    #[schemars(regex(pattern = "^ci_[a-f0-9]{32}$"))]
    pub connector_instance_id: String,
    #[schemars(range(min = 1, max = 9007199254740991_u64))]
    pub generation: u64,
    #[schemars(range(min = 1, max = 9007199254740991_u64))]
    pub configuration_revision: u64,
    #[schemars(range(max = 9007199254740991_u64))]
    pub secret_revision: u64,
}

impl ConnectionBindingV1 {
    pub(crate) fn valid(&self) -> bool {
        valid_domain_id(&self.package_id)
            && valid_digest(&self.release_digest)
            && valid_connector_id(&self.connector_instance_id)
            && (1..=MAX_REVISION).contains(&self.generation)
            && (1..=MAX_REVISION).contains(&self.configuration_revision)
            && self.secret_revision <= MAX_REVISION
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum ConnectionCauseV1 {
    Startup,
    Manual,
    Periodic,
    Recovery,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum ConnectionOutcomeV1 {
    Confirmed,
    Blocked,
    Transient,
    Deferred,
    Unconfirmed,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum ConnectionReasonV1 {
    None,
    SoftwareNotRunning,
    CredentialMissing,
    CredentialInvalid,
    NativeComponentUnavailable,
    UnsupportedVersion,
    TrustFailure,
    SoftwareStarting,
    TransportUnavailable,
    SoftwareBusy,
    Timeout,
    Unknown,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(
    tag = "kind",
    rename_all = "camelCase",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum ConnectorEventV1 {
    ConnectionCheckCompleted {
        #[schemars(range(min = 1, max = 1))]
        schema_version: u32,
        operation_id: Uuid,
        binding: ConnectionBindingV1,
        #[schemars(range(min = 1, max = 9007199254740991_u64))]
        sequence: u64,
        outcome: ConnectionOutcomeV1,
        reason: ConnectionReasonV1,
        #[schemars(regex(pattern = "^si_[a-zA-Z0-9_-]{1,128}$"))]
        software_instance_id: Option<String>,
    },
    SoftwareConnectionChanged {
        #[schemars(range(min = 1, max = 1))]
        schema_version: u32,
        binding: ConnectionBindingV1,
        #[schemars(range(min = 1, max = 9007199254740991_u64))]
        sequence: u64,
        outcome: ConnectionOutcomeV1,
        reason: ConnectionReasonV1,
        #[schemars(regex(pattern = "^si_[a-zA-Z0-9_-]{1,128}$"))]
        software_instance_id: Option<String>,
    },
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(untagged)]
pub enum ConnectorWireContractV1 {
    Command(ConnectorControlCommandV1),
    Event(ConnectorEventV1),
}

pub fn decode_connection_event(
    frame: &[u8],
    expected: &ConnectionBindingV1,
) -> Result<ConnectorEventV1, PluginError> {
    if frame.is_empty() || frame.len() > CONTROL_FRAME_LIMIT {
        return Err(PluginError::InvalidContract);
    }
    let event: ConnectorEventV1 =
        serde_json::from_slice(frame).map_err(|_| PluginError::InvalidContract)?;
    let (version, binding, sequence, operation_valid, outcome, reason, instance) = match &event {
        ConnectorEventV1::ConnectionCheckCompleted {
            schema_version,
            binding,
            sequence,
            operation_id,
            outcome,
            reason,
            software_instance_id,
        } => (
            *schema_version,
            binding,
            *sequence,
            !operation_id.is_nil(),
            *outcome,
            *reason,
            software_instance_id,
        ),
        ConnectorEventV1::SoftwareConnectionChanged {
            schema_version,
            binding,
            sequence,
            outcome,
            reason,
            software_instance_id,
        } => (
            *schema_version,
            binding,
            *sequence,
            true,
            *outcome,
            *reason,
            software_instance_id,
        ),
    };
    let valid_instance = instance
        .as_ref()
        .is_some_and(|value| valid_software_instance(value));
    let consistent = match outcome {
        ConnectionOutcomeV1::Confirmed => reason == ConnectionReasonV1::None && valid_instance,
        ConnectionOutcomeV1::Blocked => matches!(
            reason,
            ConnectionReasonV1::SoftwareNotRunning
                | ConnectionReasonV1::CredentialMissing
                | ConnectionReasonV1::CredentialInvalid
                | ConnectionReasonV1::NativeComponentUnavailable
                | ConnectionReasonV1::UnsupportedVersion
                | ConnectionReasonV1::TrustFailure
        ),
        ConnectionOutcomeV1::Deferred => reason == ConnectionReasonV1::SoftwareBusy,
        ConnectionOutcomeV1::Transient | ConnectionOutcomeV1::Unconfirmed => matches!(
            reason,
            ConnectionReasonV1::SoftwareStarting
                | ConnectionReasonV1::TransportUnavailable
                | ConnectionReasonV1::Timeout
                | ConnectionReasonV1::Unknown
        ),
    };
    if version != 1
        || binding != expected
        || !binding.valid()
        || !(1..=MAX_REVISION).contains(&sequence)
        || !operation_valid
        || (instance.is_some() && !valid_instance)
        || !consistent
    {
        return Err(PluginError::InvalidContract);
    }
    Ok(event)
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize, JsonSchema)]
#[serde(
    tag = "kind",
    rename_all = "camelCase",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum ConnectorControlCommandV1 {
    EnsureSoftwareConnection {
        #[schemars(range(min = 1, max = 1))]
        schema_version: u32,
        #[schemars(regex(
            pattern = "^(?!00000000-0000-0000-0000-000000000000$)[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
        ))]
        operation_id: Uuid,
        cause: ConnectionCauseV1,
        binding: ConnectionBindingV1,
        #[schemars(range(min = 1, max = 15000))]
        deadline_ms: u32,
    },
    CancelConnectionCheck {
        #[schemars(range(min = 1, max = 1))]
        schema_version: u32,
        #[schemars(regex(
            pattern = "^(?!00000000-0000-0000-0000-000000000000$)[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
        ))]
        operation_id: Uuid,
        binding: ConnectionBindingV1,
    },
    NativePeerChanged {
        #[schemars(range(min = 1, max = 1))]
        schema_version: u32,
        binding: ConnectionBindingV1,
        #[schemars(range(min = 1, max = 9007199254740991_u64))]
        peer_revision: u64,
        peer: Option<ConnectorBootstrapNativePeerV3>,
    },
}

impl ConnectorControlCommandV1 {
    pub fn matches_binding(&self, expected: &ConnectionBindingV1) -> bool {
        match self {
            Self::EnsureSoftwareConnection { binding, .. }
            | Self::CancelConnectionCheck { binding, .. }
            | Self::NativePeerChanged { binding, .. } => binding == expected,
        }
    }

    fn valid(&self) -> bool {
        match self {
            Self::EnsureSoftwareConnection {
                schema_version,
                operation_id,
                binding,
                deadline_ms,
                ..
            } => {
                *schema_version == 1
                    && !operation_id.is_nil()
                    && binding.valid()
                    && (1..=CONNECTION_DEADLINE_MS).contains(deadline_ms)
            }
            Self::CancelConnectionCheck {
                schema_version,
                operation_id,
                binding,
            } => *schema_version == 1 && !operation_id.is_nil() && binding.valid(),
            Self::NativePeerChanged {
                schema_version,
                binding,
                peer_revision,
                peer,
            } => {
                *schema_version == 1
                    && binding.valid()
                    && (1..=MAX_REVISION).contains(peer_revision)
                    && peer.as_ref().is_none_or(valid_native_peer)
            }
        }
    }
}

pub fn decode_control_frame(frame: &[u8]) -> Result<ConnectorControlCommandV1, PluginError> {
    if frame.is_empty() || frame.len() > CONTROL_FRAME_LIMIT {
        return Err(PluginError::InvalidContract);
    }
    let command: ConnectorControlCommandV1 =
        serde_json::from_slice(frame).map_err(|_| PluginError::InvalidContract)?;
    if !command.valid() {
        return Err(PluginError::InvalidContract);
    }
    Ok(command)
}
