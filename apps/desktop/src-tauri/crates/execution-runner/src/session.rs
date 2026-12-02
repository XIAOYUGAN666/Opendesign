use std::collections::HashMap;
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{ChildStdin, Stdio};
use std::sync::{Arc, Mutex as SyncMutex};
use std::time::{Duration, Instant};

use anyhow::{Context, Result, ensure};
use sha2::{Digest, Sha256};
use tokio::sync::Mutex;
use tokio_util::sync::CancellationToken;
use uuid::Uuid;

use crate::command_policy::{evaluate_command, rules};
use crate::filesystem::{self, FileOperation};
use crate::network_proxy::{HttpProxy, NetworkApprovals, SocksProxy};
use crate::process::{LaunchRequest, ProcessBackend, launch};
use crate::protocol::{
    Action, CloseRun, Decision, ExecutionEvent, ExecutionId, ExecutionRequest, ExecutionState,
    ExecutionUpdate, OpenSession, PermissionProfile, PreparedExecution, RequestedScope, ScopeRule,
    SessionHandle, StartExecution,
};
use crate::receipts::Receipts;

#[async_trait::async_trait]
pub trait BindingResolver: Send + Sync {
    async fn resolve(&self, workspace: Uuid, version: u32) -> Result<PathBuf>;
}

struct Session {
    binding: OpenSession,
    root: PathBuf,
    policy: rules::Policy,
    cancelled: CancellationToken,
}

#[derive(Clone)]
struct Preparation {
    request: ExecutionRequest,
    result: PreparedExecution,
    backend: ProcessBackend,
    cwd: PathBuf,
    target: Option<PathBuf>,
    writable: Vec<PathBuf>,
    preauthorized: Vec<RequestedScope>,
    session: Arc<Session>,
}

struct Active {
    approvals: Arc<NetworkApprovals>,
    input: SyncMutex<Option<ChildStdin>>,
}

pub struct ExecutionSessions {
    bindings: Arc<dyn BindingResolver>,
    receipts: Arc<Receipts>,
    sessions: Mutex<HashMap<Uuid, Arc<Session>>>,
    preparations: Mutex<HashMap<ExecutionId, Preparation>>,
    active: Mutex<HashMap<ExecutionId, Arc<Active>>>,
    shutdown: CancellationToken,
}

impl ExecutionSessions {
    pub fn new(
        bindings: Arc<dyn BindingResolver>,
        receipts: Receipts,
        shutdown: CancellationToken,
    ) -> Self {
        Self {
            bindings,
            receipts: Arc::new(receipts),
            sessions: Mutex::default(),
            preparations: Mutex::default(),
            active: Mutex::default(),
            shutdown,
        }
    }

    pub async fn open(&self, binding: OpenSession) -> Result<SessionHandle> {
        let root = self.root(&binding).await?;
        let mut policy = rules::Policy::empty();
        for rule in &binding.command_rules {
            let decision = match rule.decision {
                Decision::Allow => rules::Decision::Allow,
                Decision::NeedsApproval => rules::Decision::Prompt,
                Decision::NeedsHumanApproval => rules::Decision::PromptUser,
                Decision::Forbidden => rules::Decision::Forbidden,
            };
            policy.add_prefix_rule(&rule.prefix, decision)?;
        }
        let mut sessions = self.sessions.lock().await;
        if let Some((handle, _)) = sessions
            .iter()
            .find(|(_, session)| session.binding == binding && session.root == root)
        {
            return Ok(SessionHandle { handle: *handle });
        }
        let handle = Uuid::new_v4();
        sessions.insert(
            handle,
            Arc::new(Session {
                binding,
                root,
                policy,
                cancelled: self.shutdown.child_token(),
            }),
        );
        Ok(SessionHandle { handle })
    }

    async fn root(&self, binding: &OpenSession) -> Result<PathBuf> {
        ensure!(binding.binding_version > 0, "binding version required");
        let root = self
            .bindings
            .resolve(binding.workspace_id, binding.binding_version)
            .await?;
        let root = dunce::canonicalize(root)?;
        ensure!(root.is_dir(), "bound directory unavailable");
        Ok(root)
    }

    pub async fn prepare(&self, request: ExecutionRequest) -> Result<PreparedExecution> {
        let session = self
            .sessions
            .lock()
            .await
            .get(&request.session)
            .cloned()
            .context("closed execution session")?;
        self.validate_binding(&session).await?;
        let cwd = match &request.cwd {
            Some(cwd) => filesystem::resolve_path(&session.root, cwd)?,
            None => session.root.clone(),
        };
        ensure!(cwd.is_dir(), "working directory unavailable");
        let full = session.binding.profile == PermissionProfile::FullAccess;
        ensure!(
            !request.authorized.contains(&RequestedScope::OutsideSandbox),
            "sandbox override requires an exact decision"
        );
        let mut scopes = if full {
            Vec::new()
        } else {
            request.requested.clone()
        };
        let override_requested = scopes.contains(&RequestedScope::OutsideSandbox);
        let mut backend = ProcessBackend::for_profile(session.binding.profile, false);
        let (mut decision, target) = match &request.action {
            Action::Command { argv } => {
                let result = evaluate_command(
                    argv,
                    session.binding.profile,
                    override_requested,
                    &session.policy,
                );
                backend =
                    ProcessBackend::for_profile(session.binding.profile, result.bypass_sandbox);
                (result.decision, None)
            }
            Action::List { path }
            | Action::Read { path }
            | Action::Write { path, .. }
            | Action::Edit { path, .. }
            | Action::Glob { path, .. }
            | Action::Grep { path, .. } => {
                let target = filesystem::resolve_path(&session.root, path)?;
                let writing = matches!(&request.action, Action::Write { .. } | Action::Edit { .. });
                let rule = file_rule(&session, &target, writing)?;
                if rule != Decision::Forbidden
                    && !full
                    && !target.starts_with(&session.root)
                    && writing
                {
                    let parent = target.parent().context("missing file parent")?;
                    let directory = parent
                        .ancestors()
                        .find(|ancestor| {
                            ancestor.to_str().is_some_and(|relative| {
                                filesystem::resolve_path(&session.root, relative)
                                    .is_ok_and(|target| target.is_dir())
                            })
                        })
                        .context("write directory unavailable")?;
                    scopes.push(RequestedScope::Write {
                        path: directory
                            .to_str()
                            .context("invalid write directory")?
                            .to_owned(),
                    });
                }
                (rule, Some(target))
            }
        };
        let mut preauthorized = Vec::new();
        let mut approvals = Vec::new();
        if !full && matches!(request.action, Action::Command { .. }) {
            for scope in &request.authorized {
                if let RequestedScope::Write { path } = scope {
                    let path = filesystem::resolve_path(&session.root, path)?;
                    if file_rule(&session, &path, true)? == Decision::Allow {
                        preauthorized.push(scope.clone());
                    }
                }
            }
        }
        for scope in scopes {
            let rule = match &scope {
                RequestedScope::Write { path } | RequestedScope::Read { path } => file_rule(
                    &session,
                    &filesystem::resolve_path(&session.root, path)?,
                    matches!(scope, RequestedScope::Write { .. }),
                )?,
                _ => Decision::NeedsApproval,
            };
            if matches!(
                scope,
                RequestedScope::Write { .. } | RequestedScope::Read { .. }
            ) && rule == Decision::Allow
                && (has_file_rule(&session, &scope)?
                    || has_explicit_file_grant(&session, &request.authorized, &scope)?)
            {
                preauthorized.push(scope);
            } else {
                decision = strictest(
                    decision,
                    if rule == Decision::Allow {
                        Decision::NeedsApproval
                    } else {
                        rule
                    },
                );
                approvals.push(scope);
            }
        }
        let writable = write_targets(&session.root, preauthorized.iter().chain(&approvals))?;
        let mut prepared = self.preparations.lock().await;
        if let Some(previous) = prepared.get(&request.execution_id) {
            ensure!(
                previous.request == request
                    && previous.cwd == cwd
                    && previous.target == target
                    && previous.preauthorized == preauthorized
                    && previous.writable == writable,
                "execution request changed"
            );
            return Ok(previous.result.clone());
        }
        let result = PreparedExecution {
            execution_id: request.execution_id.clone(),
            approval_id: Uuid::new_v4(),
            decision,
            scopes: approvals,
        };
        prepared.insert(
            request.execution_id.clone(),
            Preparation {
                request,
                result: result.clone(),
                backend,
                cwd,
                target,
                writable,
                preauthorized,
                session,
            },
        );
        Ok(result)
    }

    async fn validate_binding(&self, session: &Session) -> Result<()> {
        ensure!(
            !session.cancelled.is_cancelled(),
            "closed execution session"
        );
        ensure!(
            self.root(&session.binding).await? == session.root,
            "workspace binding changed"
        );
        Ok(())
    }

    pub async fn execute(self: &Arc<Self>, input: StartExecution) -> Result<ExecutionUpdate> {
        let preparation = self
            .preparations
            .lock()
            .await
            .get(&input.execution_id)
            .cloned();
        let Some(p) = preparation else {
            return self.get(&input.execution_id, None);
        };
        let decision = p.result.decision;
        ensure!(decision != Decision::Forbidden, "command denied by policy");
        ensure!(
            p.result.approval_id == input.approval_id && p.result.scopes == input.granted,
            "approval scope changed"
        );
        ensure!(
            decision == Decision::Allow || input.approved,
            "operation requires approval"
        );
        self.validate_binding(&p.session).await?;

        ensure!(
            write_targets(
                &p.session.root,
                p.preauthorized.iter().chain(&input.granted),
            )? == p.writable,
            "write directory changed after preparation"
        );
        let mut network = p.session.binding.scope_rules.clone();
        network.extend(
            p.session
                .binding
                .network_rules
                .iter()
                .cloned()
                .map(|scope| ScopeRule {
                    scope,
                    decision: Decision::Allow,
                }),
        );
        network.extend(
            p.request
                .authorized
                .iter()
                .filter(|scope| matches!(scope, RequestedScope::Network { .. }))
                .cloned()
                .map(|scope| ScopeRule {
                    scope,
                    decision: Decision::Allow,
                }),
        );
        let mut backend = p.backend;
        for scope in &input.granted {
            match scope {
                RequestedScope::OutsideSandbox => backend = ProcessBackend::Host,
                RequestedScope::Write { .. } => {}
                RequestedScope::Network { .. } => network.push(ScopeRule {
                    scope: scope.clone(),
                    decision: Decision::Allow,
                }),
                RequestedScope::Read { .. } => {}
            }
        }
        if let Some(expected) = &p.target {
            let actual = match &p.request.action {
                Action::List { path }
                | Action::Read { path }
                | Action::Write { path, .. }
                | Action::Edit { path, .. }
                | Action::Glob { path, .. }
                | Action::Grep { path, .. } => filesystem::resolve_path(&p.session.root, path)?,
                Action::Command { .. } => unreachable!(),
            };
            ensure!(&actual == expected, "file target changed after preparation");
        }

        let fingerprint = hex::encode(Sha256::digest(serde_json::to_vec(&(
            &p.request.action,
            &p.request.cwd,
            &p.request.requested,
            &p.request.authorized,
            &p.request.input_directory,
            p.request.timeout_seconds,
            &p.session.binding,
        ))?));
        if !self.receipts.claim(&input.execution_id, &fingerprint)? {
            return self.get(&input.execution_id, None);
        }
        let id = input.execution_id;
        let approvals = Arc::new(NetworkApprovals::new(
            id.clone(),
            Arc::clone(&self.receipts),
            network,
            p.session.cancelled.child_token(),
        ));
        let job = Arc::new(Active {
            approvals,
            input: SyncMutex::new(None),
        });
        self.active
            .lock()
            .await
            .insert(id.clone(), Arc::clone(&job));
        let owner = Arc::clone(self);
        let execution_id = id.clone();
        tokio::spawn(async move {
            let result = owner
                .launch_job(&execution_id, p, backend, Arc::clone(&job))
                .await;
            job.approvals.cancel.cancel();
            let (state, code) = match result {
                Ok(result) => result,
                Err(_) => {
                    let _ = owner.receipts.post_event(
                        &execution_id,
                        &ExecutionEvent::Output {
                            text: "Could not start or observe the Windows execution.".into(),
                        },
                    );
                    (ExecutionState::Failed, None)
                }
            };
            let _ = owner.receipts.finish(&execution_id, state, code);
            owner.active.lock().await.remove(&execution_id);
        });
        self.get(&id, None)
    }

    async fn launch_job(
        &self,
        id: &ExecutionId,
        p: Preparation,
        backend: ProcessBackend,
        job: Arc<Active>,
    ) -> Result<(ExecutionState, Option<i32>)> {
        let inputs = match &p.request.input_directory {
            Some(path) => {
                let path = dunce::canonicalize(path)?;
                ensure!(path.is_dir(), "attachment input directory unavailable");
                Some(path)
            }
            None => None,
        };
        let mut readonly = Vec::new();
        let mut denied = Vec::new();
        for rule in &p.session.binding.scope_rules {
            match (&rule.scope, rule.decision) {
                (RequestedScope::Read { path }, Decision::Forbidden) => {
                    denied.push(filesystem::resolve_path(&p.session.root, path)?);
                }
                (RequestedScope::Write { path }, Decision::Forbidden) => {
                    readonly.push(filesystem::resolve_path(&p.session.root, path)?);
                }
                _ => {}
            }
        }
        let timeout = p.request.timeout_seconds.map(Duration::from_secs);
        let (argv, file) = command_for(p.request.action, p.target)?;
        let (proxy, socks) = if backend == ProcessBackend::WindowsMxc && file.is_none() {
            (
                Some(HttpProxy::start(Arc::clone(&job.approvals)).await?),
                Some(SocksProxy::start(Arc::clone(&job.approvals)).await?),
            )
        } else {
            (None, None)
        };
        let receipts = Arc::clone(&self.receipts);
        let id = id.clone();
        tokio::task::spawn_blocking(move || {
            if job.approvals.cancel.is_cancelled() {
                return Ok((ExecutionState::Cancelled, None));
            }
            let run = LaunchRequest {
                backend,
                argv,
                cwd: &p.cwd,
                workspace: &p.session.root,
                writable: p.writable,
                readonly,
                denied,
                inputs,
                proxy: proxy.as_ref().map(|proxy| proxy.endpoint.as_str()),
                socks: socks.as_ref().map(|proxy| proxy.endpoint.as_str()),
                stdin: Stdio::piped(),
            };
            let mut process = launch(run)?;
            let started = Instant::now();
            let out = process
                .child
                .stdout
                .take()
                .context("missing command output")?;
            let errors = process
                .child
                .stderr
                .take()
                .context("missing command errors")?;
            let workspace = p.session.root.clone();
            let output_thread = pump(
                out,
                Arc::clone(&receipts),
                id.clone(),
                file.is_none().then(|| workspace.clone()),
            );
            let error_thread = pump(errors, receipts, id, Some(workspace));
            let mut stdin = process
                .child
                .stdin
                .take()
                .context("missing command stdin")?;
            if let Some(file) = file {
                serde_json::to_writer(&mut stdin, &file)?;
                drop(stdin);
            } else if let Ok(mut input) = job.input.lock() {
                *input = Some(stdin);
            }
            let result = loop {
                if job.approvals.cancel.is_cancelled() {
                    process.close_tree();
                    let _ = process.child.wait();
                    break (ExecutionState::Cancelled, None);
                }
                if timeout.is_some_and(|timeout| started.elapsed() >= timeout) {
                    process.close_tree();
                    let _ = process.child.wait();
                    break (ExecutionState::Failed, Some(124));
                }
                if let Some(status) = process.child.try_wait()? {
                    break (
                        if status.success() {
                            ExecutionState::Succeeded
                        } else {
                            ExecutionState::Failed
                        },
                        status.code(),
                    );
                }
                std::thread::sleep(Duration::from_millis(20));
            };
            process.close_tree();
            if let Ok(mut input) = job.input.lock() {
                input.take();
            }
            let _ = output_thread.join();
            let _ = error_thread.join();
            Ok(result)
        })
        .await?
    }

    pub fn get(&self, id: &ExecutionId, after: Option<u64>) -> Result<ExecutionUpdate> {
        self.receipts
            .get_after(id, after)?
            .context("execution record not found")
    }

    pub async fn resolve_network(
        &self,
        id: &ExecutionId,
        request_id: Uuid,
        allowed: bool,
    ) -> Result<ExecutionUpdate> {
        let job = self
            .active
            .lock()
            .await
            .get(id)
            .cloned()
            .context("execution is no longer waiting")?;
        ensure!(
            job.approvals.resolve(request_id, allowed).await,
            "network request already resolved or missing"
        );
        self.get(id, None)
    }

    pub async fn write_stdin(&self, id: &ExecutionId, data: String) -> Result<()> {
        let job = self
            .active
            .lock()
            .await
            .get(id)
            .cloned()
            .context("execution stopped")?;
        tokio::task::spawn_blocking(move || -> Result<()> {
            let mut input = job
                .input
                .lock()
                .map_err(|_| anyhow::anyhow!("process input unavailable"))?;
            input
                .as_mut()
                .context("process input unavailable")?
                .write_all(data.as_bytes())?;
            Ok(())
        })
        .await?
    }

    pub async fn cancel(&self, id: &ExecutionId) -> Result<ExecutionUpdate> {
        if let Some(job) = self.active.lock().await.get(id) {
            job.approvals.cancel.cancel();
        }
        self.get(id, None)
    }

    pub async fn close(&self, handle: Uuid) {
        if let Some(session) = self.sessions.lock().await.remove(&handle) {
            session.cancelled.cancel();
            self.preparations
                .lock()
                .await
                .retain(|_, p| p.request.session != handle);
        }
    }

    pub async fn close_run(&self, run: CloseRun) {
        let handles = self
            .sessions
            .lock()
            .await
            .iter()
            .filter(|(_, session)| {
                let binding = &session.binding;
                binding.thread_id == run.thread_id
                    && binding.logical_run_id == run.logical_run_id
                    && binding.workspace_id == run.workspace_id
                    && binding.binding_version == run.binding_version
            })
            .map(|(handle, _)| *handle)
            .collect::<Vec<_>>();
        for handle in handles {
            self.close(handle).await;
        }
    }
}

fn strictest(a: Decision, b: Decision) -> Decision {
    if a == Decision::Forbidden || b == Decision::Forbidden {
        Decision::Forbidden
    } else if a == Decision::NeedsHumanApproval || b == Decision::NeedsHumanApproval {
        Decision::NeedsHumanApproval
    } else if a == Decision::NeedsApproval || b == Decision::NeedsApproval {
        Decision::NeedsApproval
    } else {
        Decision::Allow
    }
}

fn file_rule(session: &Session, target: &Path, writing: bool) -> Result<Decision> {
    let mut decision = Decision::Allow;
    for rule in &session.binding.scope_rules {
        if scope_matches_file(session, &rule.scope, target, writing)? {
            decision = strictest(decision, rule.decision);
        }
    }
    Ok(decision)
}

fn has_file_rule(session: &Session, scope: &RequestedScope) -> Result<bool> {
    has_explicit_file_grant(
        session,
        &session
            .binding
            .scope_rules
            .iter()
            .map(|rule| rule.scope.clone())
            .collect::<Vec<_>>(),
        scope,
    )
}

fn has_explicit_file_grant(
    session: &Session,
    granted: &[RequestedScope],
    scope: &RequestedScope,
) -> Result<bool> {
    let (path, writing) = match scope {
        RequestedScope::Write { path } => (path, true),
        RequestedScope::Read { path } => (path, false),
        _ => return Ok(false),
    };
    let target = filesystem::resolve_path(&session.root, path)?;
    for existing in granted {
        if scope_matches_file(session, existing, &target, writing)? {
            return Ok(true);
        }
    }
    Ok(false)
}

fn scope_matches_file(
    session: &Session,
    scope: &RequestedScope,
    target: &Path,
    writing: bool,
) -> Result<bool> {
    let directory = match scope {
        RequestedScope::Write { path } if writing => path,
        RequestedScope::Read { path } if !writing => path,
        _ => return Ok(false),
    };
    Ok(target.starts_with(filesystem::resolve_path(&session.root, directory)?))
}

fn write_targets<'a>(
    root: &Path,
    scopes: impl Iterator<Item = &'a RequestedScope>,
) -> Result<Vec<PathBuf>> {
    scopes
        .filter_map(|scope| match scope {
            RequestedScope::Write { path } => {
                Some(filesystem::resolve_path(root, path).map_err(Into::into))
            }
            _ => None,
        })
        .collect()
}

fn command_for(
    action: Action,
    target: Option<PathBuf>,
) -> Result<(Vec<String>, Option<FileOperation>)> {
    if let Action::Command { argv } = action {
        return Ok((argv, None));
    }
    let exe = std::env::current_exe()?
        .into_os_string()
        .into_string()
        .map_err(|_| anyhow::anyhow!("non-Unicode executable path"))?;
    let path = target.context("file path missing")?;
    let file = match action {
        Action::Command { .. } => unreachable!(),
        Action::List { .. } => FileOperation::List { path },
        Action::Read { .. } => FileOperation::Read { path },
        Action::Glob { pattern, .. } => FileOperation::Glob { path, pattern },
        Action::Grep {
            pattern,
            glob,
            max_count,
            ..
        } => FileOperation::Grep {
            path,
            pattern,
            glob,
            max_count,
        },
        Action::Edit {
            old_string,
            new_string,
            replace_all,
            ..
        } => FileOperation::Edit {
            path,
            old_string,
            new_string,
            replace_all,
        },
        Action::Write {
            content,
            expected_digest,
            ..
        } => FileOperation::Write {
            path,
            content,
            expected_digest,
        },
    };
    Ok((vec![exe, filesystem::HELPER_ARG.into()], Some(file)))
}

fn pump(
    mut pipe: impl Read + Send + 'static,
    receipts: Arc<Receipts>,
    id: ExecutionId,
    workspace: Option<PathBuf>,
) -> std::thread::JoinHandle<()> {
    std::thread::spawn(move || {
        let mut captured = Vec::new();
        let _ = (&mut pipe).take(4 * 1024 * 1024).read_to_end(&mut captured);
        let _ = io::copy(&mut pipe, &mut io::sink());
        if !captured.is_empty() {
            let output = String::from_utf8_lossy(&captured);
            let text = match workspace {
                Some(workspace) => public_command_output(&output, &workspace),
                None => output.into_owned(),
            };
            let _ = receipts.post_event(&id, &ExecutionEvent::Output { text });
        }
    })
}

fn public_command_output(output: &str, workspace: &Path) -> String {
    let root = workspace.to_string_lossy();
    let forward = root.replace('\\', "/");
    let pattern = format!(
        r#"(?i)(?:\\\\\?\\)?(?:{}|{})(?P<suffix>[/\\\s'"\x60),;:]|$)"#,
        regex::escape(&root),
        regex::escape(&forward),
    );
    regex::Regex::new(&pattern)
        .expect("escaped workspace path")
        .replace_all(output, "/workspace${suffix}")
        .into_owned()
}

#[cfg(test)]
mod output_tests {
    use super::public_command_output;
    use std::path::Path;

    #[test]
    fn command_results_use_the_workspace_alias_for_the_private_root() {
        let output = "D:\\Local Project\r\nd:/local project/result.txt\n\\\\?\\D:\\Local Project\\file.txt\nD:\\Local Project Notes";
        assert_eq!(
            public_command_output(output, Path::new(r"D:\Local Project")),
            "/workspace\r\n/workspace/result.txt\n/workspace\\file.txt\n/workspace Notes",
        );
    }
}
