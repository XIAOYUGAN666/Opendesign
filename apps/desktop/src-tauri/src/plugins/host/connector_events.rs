//! Ordered dispatch of connection events, independent of execution status.

use std::collections::HashMap;
use tokio::sync::{oneshot, watch};
use uuid::Uuid;

use super::connector_control::{decode_connection_event, ConnectionBindingV1, ConnectorEventV1};
use super::types::PluginError;

pub struct ConnectorEventDispatcher {
    binding: ConnectionBindingV1,
    sequence: u64,
    completions: HashMap<Uuid, oneshot::Sender<ConnectorEventV1>>,
    changes: watch::Sender<Option<ConnectorEventV1>>,
}

impl ConnectorEventDispatcher {
    pub fn new(binding: ConnectionBindingV1) -> Self {
        let (changes, _) = watch::channel(None);
        Self {
            binding,
            sequence: 0,
            completions: HashMap::new(),
            changes,
        }
    }

    pub fn subscribe(&self) -> watch::Receiver<Option<ConnectorEventV1>> {
        self.changes.subscribe()
    }

    pub fn accepts(&self, command: &super::connector_control::ConnectorControlCommandV1) -> bool {
        command.matches_binding(&self.binding)
    }

    pub fn register(
        &mut self,
        id: Uuid,
    ) -> Result<oneshot::Receiver<ConnectorEventV1>, PluginError> {
        if id.is_nil() || self.completions.contains_key(&id) {
            return Err(PluginError::InvalidContract);
        }
        let (sender, receiver) = oneshot::channel();
        self.completions.insert(id, sender);
        Ok(receiver)
    }

    pub fn cancel(&mut self, id: Uuid) {
        self.completions.remove(&id);
    }

    pub fn dispatch(&mut self, frame: &[u8]) -> Result<bool, PluginError> {
        let event = decode_connection_event(frame, &self.binding)?;
        let (sequence, operation) = match &event {
            ConnectorEventV1::ConnectionCheckCompleted {
                sequence,
                operation_id,
                ..
            } => (*sequence, Some(*operation_id)),
            ConnectorEventV1::SoftwareConnectionChanged { sequence, .. } => (*sequence, None),
        };
        if self.sequence.checked_add(1) != Some(sequence) {
            return Err(PluginError::InvalidContract);
        }
        self.sequence = sequence;
        if let Some(id) = operation {
            return Ok(self
                .completions
                .remove(&id)
                .is_some_and(|sender| sender.send(event).is_ok()));
        }
        self.changes.send_replace(Some(event));
        Ok(true)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn binding() -> ConnectionBindingV1 {
        ConnectionBindingV1 {
            package_id: "fixture".into(),
            release_digest: format!("sha256:{}", "a".repeat(64)),
            connector_instance_id: format!("ci_{}", "b".repeat(32)),
            generation: 1,
            configuration_revision: 1,
            secret_revision: 0,
        }
    }

    fn event(kind: &str, sequence: u64, id: Option<Uuid>) -> Vec<u8> {
        let mut value = json!({"kind":kind,"schemaVersion":1,"binding":binding(),"sequence":sequence,"outcome":"confirmed","reason":"none","softwareInstanceId":"si_fixture"});
        if let Some(id) = id {
            value["operationId"] = json!(id);
        }
        serde_json::to_vec(&value).unwrap()
    }

    #[tokio::test]
    async fn completions_are_independent_from_coalesced_state_and_cancelled_results_are_ignored() {
        let mut dispatcher = ConnectorEventDispatcher::new(binding());
        let mut changes = dispatcher.subscribe();
        let first = Uuid::new_v4();
        let completed = dispatcher.register(first).unwrap();
        assert!(dispatcher
            .dispatch(&event("softwareConnectionChanged", 1, None))
            .unwrap());
        assert!(dispatcher
            .dispatch(&event("connectionCheckCompleted", 2, Some(first)))
            .unwrap());
        assert!(completed.await.is_ok());
        assert!(changes.has_changed().unwrap());
        changes.borrow_and_update();
        let cancelled = Uuid::new_v4();
        let receiver = dispatcher.register(cancelled).unwrap();
        dispatcher.cancel(cancelled);
        assert!(!dispatcher
            .dispatch(&event("connectionCheckCompleted", 3, Some(cancelled)))
            .unwrap());
        assert!(receiver.await.is_err());
        assert!(!changes.has_changed().unwrap());
        assert!(dispatcher
            .dispatch(&event("softwareConnectionChanged", 4, None))
            .unwrap());
        assert!(dispatcher
            .dispatch(&event("softwareConnectionChanged", 4, None))
            .is_err());
    }
}
