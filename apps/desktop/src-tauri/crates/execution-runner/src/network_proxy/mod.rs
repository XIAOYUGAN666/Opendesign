mod domain_matcher;
mod http_proxy;
mod socks5;

use std::collections::HashMap;
use std::sync::Arc;

use tokio::sync::{Mutex, oneshot};
use tokio_util::sync::CancellationToken;
use uuid::Uuid;

use crate::protocol::{
    Decision, ExecutionEvent, ExecutionId, NetworkProtocol, RequestedScope, ScopeRule,
};
use crate::receipts::Receipts;

#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) struct Destination {
    pub protocol: NetworkProtocol,
    pub host: String,
    pub port: u16,
}

struct PendingRequest {
    decision: Option<bool>,
    reply: Option<oneshot::Sender<bool>>,
}

pub struct NetworkApprovals {
    execution_id: ExecutionId,
    receipts: Arc<Receipts>,
    rules: Vec<ScopeRule>,
    pending: Mutex<HashMap<Uuid, PendingRequest>>,
    pub cancel: CancellationToken,
}

impl NetworkApprovals {
    pub fn new(
        execution_id: ExecutionId,
        receipts: Arc<Receipts>,
        rules: Vec<ScopeRule>,
        cancel: CancellationToken,
    ) -> Self {
        Self {
            execution_id,
            receipts,
            rules,
            pending: Mutex::default(),
            cancel,
        }
    }

    async fn authorize(&self, target: Destination) -> bool {
        if self.cancel.is_cancelled() {
            return false;
        }
        let mut allowed = false;
        let mut prompt = false;
        let mut requires_human = false;
        for rule in &self.rules {
            if matches!(&rule.scope, RequestedScope::Network { protocol, host, port }
                if *protocol == target.protocol && *port == target.port
                    && domain_matcher::normalize_host(host) == target.host)
            {
                match rule.decision {
                    Decision::Forbidden => return false,
                    Decision::Allow => allowed = true,
                    Decision::NeedsApproval => prompt = true,
                    Decision::NeedsHumanApproval => requires_human = true,
                }
            }
        }
        if allowed && !prompt && !requires_human {
            return true;
        }

        let request_id = Uuid::new_v4();
        let (reply, wait) = oneshot::channel();
        let mut pending = self.pending.lock().await;
        pending.insert(
            request_id,
            PendingRequest {
                decision: None,
                reply: Some(reply),
            },
        );
        let event = ExecutionEvent::NetworkApprovalRequired {
            request_id,
            protocol: target.protocol,
            host: target.host,
            port: target.port,
            requires_human,
        };
        if self
            .receipts
            .post_event(&self.execution_id, &event)
            .is_err()
        {
            pending.remove(&request_id);
            return false;
        }
        drop(pending);
        tokio::select! {
            _ = self.cancel.cancelled() => false,
            outcome = wait => outcome.unwrap_or(false),
        }
    }

    pub async fn resolve(&self, request_id: Uuid, allowed: bool) -> bool {
        let mut pending = self.pending.lock().await;
        let Some(request) = pending.get(&request_id) else {
            return false;
        };
        if let Some(previous) = request.decision {
            return previous == allowed;
        }
        if self.cancel.is_cancelled() {
            return false;
        }
        let all_resolved = pending
            .iter()
            .all(|(candidate, existing)| *candidate == request_id || existing.decision.is_some());
        if self
            .receipts
            .record_network_decision(&self.execution_id, request_id, allowed, all_resolved)
            .is_err()
        {
            return false;
        }
        let request = pending
            .get_mut(&request_id)
            .expect("request held under lock");
        request.decision = Some(allowed);
        if let Some(reply) = request.reply.take() {
            let _ = reply.send(allowed);
        }
        true
    }
}

pub use http_proxy::HttpProxy;
pub use socks5::SocksProxy;
