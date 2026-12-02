use std::io::{self, Write};
use std::path::PathBuf;
use std::sync::{Arc, Mutex as SyncMutex};

use anyhow::{Context, Result, ensure};
use axum::Router;
use axum::extract::{Request, State};
use axum::http::{StatusCode, header::AUTHORIZATION};
use axum::middleware::{self, Next};
use axum::response::{IntoResponse, Response};
use rmcp::handler::server::{router::tool::ToolRouter, wrapper::Parameters};
use rmcp::model::{ServerCapabilities, ServerConfig};
use rmcp::transport::streamable_http_server::{
    StreamableHttpServerConfig, StreamableHttpService, session::local::LocalSessionManager,
};
use rmcp::{ErrorData, Json, ServerHandler, tool, tool_handler, tool_router};
use serde::{Deserialize, Serialize};
use subtle::ConstantTimeEq;
use tokio::net::TcpListener;
use tokio_util::sync::CancellationToken;
use uuid::Uuid;

use crate::protocol::{
    Acknowledged, CancelExecution, CloseRun, ExecutionRequest, ExecutionUpdate, OpenSession,
    PreparedExecution, ReadExecution, ResolveNetwork, SessionHandle, StartExecution, WriteStdin,
};
use crate::receipts::Receipts;
use crate::session::{BindingResolver, ExecutionSessions};

pub const SERVER_ARG: &str = "--serve";

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Startup {
    receipt_directory: PathBuf,
    token: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct BindRequest {
    workspace_id: Uuid,
    binding_version: u32,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct BindResponse {
    path: Option<PathBuf>,
}

struct PipeBindings(SyncMutex<()>);

#[async_trait::async_trait]
impl BindingResolver for PipeBindings {
    async fn resolve(&self, workspace: Uuid, version: u32) -> Result<PathBuf> {
        // One exchange at a time on the private parent/child channel.
        tokio::task::block_in_place(|| {
            let _channel = self
                .0
                .lock()
                .map_err(|_| anyhow::anyhow!("desktop channel unavailable"))?;
            write_control(&BindRequest {
                workspace_id: workspace,
                binding_version: version,
            })?;
            read_control::<BindResponse>()?
                .path
                .context("workspace binding unavailable")
        })
    }
}

fn read_control<T: serde::de::DeserializeOwned>() -> Result<T> {
    let mut line = String::new();
    ensure!(
        io::stdin().read_line(&mut line)? != 0 && line.len() <= 256 * 1024,
        "invalid desktop control frame"
    );
    Ok(serde_json::from_str(&line)?)
}

fn write_control<T: Serialize>(message: &T) -> Result<()> {
    let mut output = io::stdout().lock();
    serde_json::to_writer(&mut output, message)?;
    output.write_all(b"\n")?;
    output.flush()?;
    Ok(())
}

#[derive(Clone)]
struct NativeService {
    engine: Arc<ExecutionSessions>,
    tool_router: ToolRouter<Self>,
}

#[tool_router]
impl NativeService {
    #[tool(description = "Open a private execution session for a desktop workspace binding.")]
    async fn open_session(
        &self,
        Parameters(input): Parameters<OpenSession>,
    ) -> Result<Json<SessionHandle>, ErrorData> {
        self.engine
            .open(input)
            .await
            .map(Json)
            .map_err(|_| rejected("binding unavailable"))
    }

    #[tool(description = "Describe the decision and scope for a proposed execution.")]
    async fn prepare(
        &self,
        Parameters(input): Parameters<ExecutionRequest>,
    ) -> Result<Json<PreparedExecution>, ErrorData> {
        self.engine
            .prepare(input)
            .await
            .map(Json)
            .map_err(|_| rejected("could not prepare this operation"))
    }

    #[tool(description = "Start or recover an execution identified by its stable action identity.")]
    async fn execute(
        &self,
        Parameters(input): Parameters<StartExecution>,
    ) -> Result<Json<ExecutionUpdate>, ErrorData> {
        self.engine
            .execute(input)
            .await
            .map(Json)
            .map_err(|_| rejected("invalid approval, binding, or execution"))
    }

    #[tool(description = "Read an existing execution receipt and its next event.")]
    async fn get_execution(
        &self,
        Parameters(input): Parameters<ReadExecution>,
    ) -> Result<Json<ExecutionUpdate>, ErrorData> {
        self.engine
            .get(&input.execution_id, input.after)
            .map(Json)
            .map_err(|_| rejected("execution receipt unavailable"))
    }

    #[tool(description = "Return a decision to a pending network connection.")]
    async fn resolve_network(
        &self,
        Parameters(input): Parameters<ResolveNetwork>,
    ) -> Result<Json<ExecutionUpdate>, ErrorData> {
        self.engine
            .resolve_network(&input.execution_id, input.request_id, input.allowed)
            .await
            .map(Json)
            .map_err(|_| rejected("network request unavailable"))
    }

    #[tool(description = "Send input to the running process.")]
    async fn write_stdin(
        &self,
        Parameters(input): Parameters<WriteStdin>,
    ) -> Result<Json<Acknowledged>, ErrorData> {
        self.engine
            .write_stdin(&input.execution_id, input.data)
            .await
            .map(|()| Json(Acknowledged { accepted: true }))
            .map_err(|_| rejected("process input unavailable"))
    }

    #[tool(description = "Cancel an execution and its process tree.")]
    async fn cancel(
        &self,
        Parameters(input): Parameters<CancelExecution>,
    ) -> Result<Json<ExecutionUpdate>, ErrorData> {
        self.engine
            .cancel(&input.execution_id)
            .await
            .map(Json)
            .map_err(|_| rejected("execution receipt unavailable"))
    }

    #[tool(description = "Close an execution session and cancel its remaining processes.")]
    async fn close_session(
        &self,
        Parameters(input): Parameters<SessionHandle>,
    ) -> Json<Acknowledged> {
        self.engine.close(input.handle).await;
        Json(Acknowledged { accepted: true })
    }

    #[tool(description = "End a logical run and cancel its remaining local processes.")]
    async fn close_run(&self, Parameters(input): Parameters<CloseRun>) -> Json<Acknowledged> {
        self.engine.close_run(input).await;
        Json(Acknowledged { accepted: true })
    }
}

fn rejected(message: &'static str) -> ErrorData {
    ErrorData::invalid_params(message, None)
}

#[tool_handler(router = self.tool_router)]
impl ServerHandler for NativeService {
    fn get_info(&self) -> ServerConfig {
        ServerConfig::new(ServerCapabilities::builder().enable_tools().build())
    }
}

async fn authorize(State(token): State<Arc<String>>, request: Request, next: Next) -> Response {
    let mut values = request.headers().get_all(AUTHORIZATION).iter();
    let supplied = values
        .next()
        .and_then(|header| header.as_bytes().strip_prefix(b"Bearer "));
    if supplied.is_some_and(|value| bool::from(value.ct_eq(token.as_bytes())))
        && values.next().is_none()
    {
        return next.run(request).await;
    }
    StatusCode::UNAUTHORIZED.into_response()
}

pub fn run() -> Result<()> {
    let config = read_control::<Startup>()?;
    ensure!(
        config.token.len() >= 32 && config.receipt_directory.is_absolute(),
        "invalid desktop startup"
    );
    let receipts = Receipts::open(&config.receipt_directory)?;
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .enable_all()
        .build()?;
    runtime.block_on(async move {
        let listener = TcpListener::bind((std::net::Ipv4Addr::LOCALHOST, 0)).await?;
        let address = listener.local_addr()?;
        let shutdown = CancellationToken::new();
        let engine = Arc::new(ExecutionSessions::new(
            Arc::new(PipeBindings(SyncMutex::new(()))),
            receipts,
            shutdown.clone(),
        ));
        let service = StreamableHttpService::new(
            move || {
                Ok(NativeService {
                    engine: Arc::clone(&engine),
                    tool_router: NativeService::tool_router(),
                })
            },
            Arc::new(LocalSessionManager::default()),
            StreamableHttpServerConfig::default(),
        );
        let app =
            Router::new()
                .route_service("/mcp", service)
                .layer(middleware::from_fn_with_state(
                    Arc::new(config.token),
                    authorize,
                ));
        write_control(&serde_json::json!({"port": address.port()}))?;
        let result = axum::serve(listener, app).await;
        shutdown.cancel();
        Ok(result?)
    })
}
