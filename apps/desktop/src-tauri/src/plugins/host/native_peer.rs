//! Generic identity derived from a previously authenticated native process.

use super::connector_control::{
    ConnectionBindingV1, ConnectorBootstrapNativePeerV3, ConnectorControlCommandV1,
};
use super::types::PluginError;
use tokio::sync::Notify;

pub const NATIVE_PEER_PIPE_ACCEPT_WINDOW: std::time::Duration =
    std::time::Duration::from_secs(8);
pub const NATIVE_PEER_WAIT_TIMEOUT: std::time::Duration = std::time::Duration::from_secs(9);

/// Serializes native Bridge retries around startup and explicit user reconnects.
/// It has no timer: a failed native handshake cannot become a polling loop.
#[derive(Clone, Default)]
pub struct NativePeerRetryGate {
    requested: std::sync::Arc<Notify>,
    paused: std::sync::Arc<std::sync::atomic::AtomicBool>,
}

impl NativePeerRetryGate {
    pub fn request(&self) {
        self.paused
            .store(false, std::sync::atomic::Ordering::Release);
        self.requested.notify_one();
    }

    pub fn pause(&self) {
        self.paused
            .store(true, std::sync::atomic::Ordering::Release);
    }

    pub fn is_paused(&self) -> bool {
        self.paused.load(std::sync::atomic::Ordering::Acquire)
    }

    pub async fn wait_for_request(&self) {
        self.requested.notified().await;
    }
}

pub struct NativePeerExpectation {
    pub binding: ConnectionBindingV1,
    pub connector_build_id: String,
    pub contract_digest: String,
    pub software_instance_id: String,
}

pub struct NativePeerBroker {
    expectation: NativePeerExpectation,
    revision: u64,
}

impl NativePeerBroker {
    pub fn new(expectation: NativePeerExpectation) -> Self {
        Self {
            expectation,
            revision: 0,
        }
    }

    pub fn register(
        &mut self,
        peer: ConnectorBootstrapNativePeerV3,
    ) -> Result<ConnectorControlCommandV1, PluginError> {
        if peer.connector_build_id != self.expectation.connector_build_id
            || peer.contract_digest != self.expectation.contract_digest
            || peer.software_instance_id != self.expectation.software_instance_id
        {
            return Err(PluginError::AttachmentRejected);
        }
        self.next(Some(peer))
    }

    pub fn revoke(
        &mut self,
        expected_revision: u64,
    ) -> Result<Option<ConnectorControlCommandV1>, PluginError> {
        if self.revision != expected_revision {
            return Ok(None);
        }
        self.next(None).map(Some)
    }

    fn next(
        &mut self,
        peer: Option<ConnectorBootstrapNativePeerV3>,
    ) -> Result<ConnectorControlCommandV1, PluginError> {
        let revision = self
            .revision
            .checked_add(1)
            .filter(|value| *value <= super::types::MAX_REVISION)
            .ok_or(PluginError::RevisionConflict)?;
        let command = ConnectorControlCommandV1::NativePeerChanged {
            schema_version: 1,
            binding: self.expectation.binding.clone(),
            peer_revision: revision,
            peer,
        };
        let frame = zeroize::Zeroizing::new(
            serde_json::to_vec(&command).map_err(|_| PluginError::InvalidContract)?,
        );
        super::connector_control::decode_control_frame(&frame)?;
        self.revision = revision;
        Ok(command)
    }
}

pub fn software_instance_id(
    executable_name: &str,
    process_id: u32,
    created_ticks: u64,
) -> Result<String, PluginError> {
    if executable_name.is_empty()
        || executable_name.len() > 260
        || !executable_name.is_ascii()
        || executable_name
            .bytes()
            .any(|byte| matches!(byte, b'/' | b'\\' | b':' | 0..=31))
        || process_id == 0
        || created_ticks == 0
    {
        return Err(PluginError::InvalidContract);
    }
    let value = format!(
        "{}:{process_id}:{created_ticks}",
        executable_name.to_ascii_lowercase()
    );
    let digest = super::trust::sha256(value.as_bytes());
    Ok(format!("si_{}", digest.trim_start_matches("sha256:")))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn authenticated_process_identity_matches_connector_and_changes_on_pid_reuse() {
        let first = software_instance_id("Rhino.exe", 1234, 100).unwrap();
        assert_eq!(
            first,
            "si_400bb92c9c2767ffdccbd7055299dff55f8261fc7f960bc75d4388a1f6623e40"
        );
        assert_ne!(first, software_instance_id("Rhino.exe", 1234, 101).unwrap());
        assert!(software_instance_id("C:\\Rhino.exe", 1234, 100).is_err());
    }

    #[test]
    fn host_native_peer_windows_cover_the_bridge_retry_cycle() {
        let bridge_connect_timeout = std::time::Duration::from_millis(1500);
        let bridge_max_retry_delay = std::time::Duration::from_secs(5);
        assert!(NATIVE_PEER_PIPE_ACCEPT_WINDOW > bridge_connect_timeout + bridge_max_retry_delay);
        assert!(NATIVE_PEER_WAIT_TIMEOUT >= NATIVE_PEER_PIPE_ACCEPT_WINDOW);
    }

    #[test]
    fn stale_native_disconnect_cannot_revoke_the_new_peer() {
        use super::super::connector_control::PrivateText;
        let binding = ConnectionBindingV1 {
            package_id: "fixture".into(),
            release_digest: format!("sha256:{}", "a".repeat(64)),
            connector_instance_id: format!("ci_{}", "b".repeat(32)),
            generation: 1,
            configuration_revision: 1,
            secret_revision: 0,
        };
        let build = format!("sha256:{}", "c".repeat(64));
        let contract = format!("sha256:{}", "d".repeat(64));
        let peer = ConnectorBootstrapNativePeerV3 {
            host: "127.0.0.1".into(),
            port: 12345,
            token: PrivateText::new("s".repeat(40)),
            generation: 1,
            connector_build_id: build.clone(),
            contract_digest: contract.clone(),
            software_instance_id: "si_fixture".into(),
        };
        let mut broker = NativePeerBroker::new(NativePeerExpectation {
            binding,
            connector_build_id: build,
            contract_digest: contract,
            software_instance_id: "si_fixture".into(),
        });
        let mut wrong = peer.clone();
        wrong.software_instance_id = "si_wrong".into();
        assert!(broker.register(wrong).is_err());
        assert!(broker.register(peer.clone()).is_ok());
        assert!(broker.register(peer).is_ok());
        assert!(broker.revoke(1).unwrap().is_none());
        assert!(broker.revoke(2).unwrap().is_some());
    }

    #[tokio::test]
    async fn native_peer_retries_wait_for_an_explicit_request_after_a_failed_attempt() {
        let gate = std::sync::Arc::new(NativePeerRetryGate::default());
        let attempts = std::sync::Arc::new(std::sync::atomic::AtomicUsize::new(0));
        let worker_gate = gate.clone();
        let worker_attempts = attempts.clone();
        let worker = tokio::spawn(async move {
            loop {
                worker_attempts.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
                worker_gate.wait_for_request().await;
            }
        });

        tokio::time::sleep(std::time::Duration::from_millis(30)).await;
        assert_eq!(attempts.load(std::sync::atomic::Ordering::SeqCst), 1);

        gate.request();
        tokio::time::timeout(std::time::Duration::from_secs(1), async {
            while attempts.load(std::sync::atomic::Ordering::SeqCst) != 2 {
                tokio::task::yield_now().await;
            }
        })
        .await
        .unwrap();
        worker.abort();
    }
}
