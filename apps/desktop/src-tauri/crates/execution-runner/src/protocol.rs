use std::fmt;
use std::str::FromStr;

use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use uuid::Uuid;

#[derive(Clone, Debug, Eq, Hash, PartialEq, Serialize, Deserialize)]
#[serde(try_from = "String", into = "String")]
pub struct ExecutionId(String);

impl JsonSchema for ExecutionId {
    fn schema_name() -> std::borrow::Cow<'static, str> {
        "ExecutionId".into()
    }

    fn json_schema(_: &mut schemars::SchemaGenerator) -> schemars::Schema {
        schemars::json_schema!({"type": "string", "pattern": "^[0-9a-f]{64}$"})
    }
}

impl FromStr for ExecutionId {
    type Err = &'static str;

    fn from_str(input: &str) -> Result<Self, Self::Err> {
        if input.len() == 64
            && input
                .bytes()
                .all(|byte| matches!(byte, b'0'..=b'9' | b'a'..=b'f'))
        {
            Ok(Self(input.to_owned()))
        } else {
            Err("invalid execution identity")
        }
    }
}

impl TryFrom<String> for ExecutionId {
    type Error = &'static str;

    fn try_from(value: String) -> Result<Self, Self::Error> {
        value.parse()
    }
}

impl From<ExecutionId> for String {
    fn from(value: ExecutionId) -> Self {
        value.0
    }
}

impl fmt::Display for ExecutionId {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.0)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "snake_case")]
pub enum ExecutionState {
    Prepared,
    Waiting,
    Running,
    Succeeded,
    Failed,
    Rejected,
    Cancelled,
    Unknown,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(
    tag = "type",
    rename_all = "camelCase",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum ExecutionEvent {
    NetworkApprovalRequired {
        request_id: Uuid,
        protocol: NetworkProtocol,
        host: String,
        port: u16,
        requires_human: bool,
    },
    Output {
        text: String,
    },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "lowercase")]
pub enum NetworkProtocol {
    Http,
    Https,
    Socks5,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ExecutionUpdate {
    pub execution_id: ExecutionId,
    pub cursor: u64,
    pub state: ExecutionState,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub event: Option<ExecutionEvent>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub exit_code: Option<i32>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "snake_case")]
pub enum PermissionProfile {
    AskUser,
    AutoReview,
    FullAccess,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct OpenSession {
    pub thread_id: Uuid,
    pub logical_run_id: Uuid,
    pub workspace_id: Uuid,
    pub binding_version: u32,
    pub profile: PermissionProfile,
    #[serde(default)]
    pub command_rules: Vec<CommandRule>,
    #[serde(default)]
    pub network_rules: Vec<RequestedScope>,
    #[serde(default)]
    pub scope_rules: Vec<ScopeRule>,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ScopeRule {
    pub scope: RequestedScope,
    pub decision: Decision,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CommandRule {
    pub prefix: Vec<String>,
    pub decision: Decision,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SessionHandle {
    pub handle: Uuid,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(
    tag = "kind",
    rename_all = "camelCase",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum Action {
    Command {
        argv: Vec<String>,
    },
    List {
        path: String,
    },
    Read {
        path: String,
    },
    Write {
        path: String,
        content: String,
        expected_digest: Option<String>,
    },
    Edit {
        path: String,
        old_string: String,
        new_string: String,
        replace_all: bool,
    },
    Glob {
        path: String,
        pattern: String,
    },
    Grep {
        path: String,
        pattern: String,
        glob: Option<String>,
        max_count: Option<usize>,
    },
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ExecutionRequest {
    pub session: Uuid,
    pub execution_id: ExecutionId,
    pub action: Action,
    pub cwd: Option<String>,
    #[serde(default)]
    pub requested: Vec<RequestedScope>,
    #[serde(default)]
    pub authorized: Vec<RequestedScope>,
    pub input_directory: Option<String>,
    pub timeout_seconds: Option<u64>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum Decision {
    Allow,
    NeedsApproval,
    NeedsHumanApproval,
    Forbidden,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreparedExecution {
    pub execution_id: ExecutionId,
    pub approval_id: Uuid,
    pub decision: Decision,
    pub scopes: Vec<RequestedScope>,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(
    tag = "kind",
    rename_all = "camelCase",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum RequestedScope {
    Write {
        path: String,
    },
    Read {
        path: String,
    },
    Network {
        protocol: NetworkProtocol,
        host: String,
        port: u16,
    },
    OutsideSandbox,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StartExecution {
    pub execution_id: ExecutionId,
    pub approval_id: Uuid,
    pub approved: bool,
    pub granted: Vec<RequestedScope>,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ReadExecution {
    pub execution_id: ExecutionId,
    pub after: Option<u64>,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ResolveNetwork {
    pub execution_id: ExecutionId,
    pub request_id: Uuid,
    pub allowed: bool,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct WriteStdin {
    pub execution_id: ExecutionId,
    pub data: String,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CancelExecution {
    pub execution_id: ExecutionId,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CloseRun {
    pub thread_id: Uuid,
    pub logical_run_id: Uuid,
    pub workspace_id: Uuid,
    pub binding_version: u32,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Acknowledged {
    pub accepted: bool,
}

#[derive(JsonSchema)]
#[allow(dead_code)]
struct RunnerContract {
    open_session: OpenSession,
    session_handle: SessionHandle,
    execution_request: ExecutionRequest,
    prepared_execution: PreparedExecution,
    start_execution: StartExecution,
    read_execution: ReadExecution,
    resolve_network: ResolveNetwork,
    write_stdin: WriteStdin,
    cancel_execution: CancelExecution,
    close_run: CloseRun,
    execution_update: ExecutionUpdate,
    acknowledged: Acknowledged,
}

pub fn export_schema() -> schemars::Schema {
    schemars::schema_for!(RunnerContract)
}
