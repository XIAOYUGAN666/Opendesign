//! Serial control writes and per-operation connection completions.

use std::{
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
    time::Duration,
};
use tokio::io::{AsyncWrite, AsyncWriteExt};
use uuid::Uuid;

use super::connector_control::{
    decode_bootstrap_frame, decode_control_frame, ConnectorControlCommandV1, ConnectorEventV1,
    CONTROL_FRAME_LIMIT,
};
use super::connector_events::ConnectorEventDispatcher;
use super::types::PluginError;

pub async fn write_bootstrap_frame<W: AsyncWrite + Unpin>(
    writer: &mut W,
    frame: &[u8],
) -> Result<(), PluginError> {
    if frame.iter().any(|byte| matches!(byte, b'\n' | b'\r')) {
        return Err(PluginError::InvalidContract);
    }
    decode_bootstrap_frame(frame)?;
    writer
        .write_all(frame)
        .await
        .map_err(|_| PluginError::ConnectorExited)?;
    writer
        .write_all(b"\n")
        .await
        .map_err(|_| PluginError::ConnectorExited)?;
    writer
        .flush()
        .await
        .map_err(|_| PluginError::ConnectorExited)
}

pub struct ConnectorTransport<W> {
    writer: tokio::sync::Mutex<W>,
    events: Arc<Mutex<ConnectorEventDispatcher>>,
    write_incomplete: AtomicBool,
}

struct PendingCompletion {
    events: Arc<Mutex<ConnectorEventDispatcher>>,
    operation_id: Uuid,
}

impl Drop for PendingCompletion {
    fn drop(&mut self) {
        if let Ok(mut events) = self.events.lock() {
            events.cancel(self.operation_id);
        }
    }
}

impl<W: AsyncWrite + Unpin> ConnectorTransport<W> {
    pub fn subscribe_changes(
        &self,
    ) -> Result<tokio::sync::watch::Receiver<Option<ConnectorEventV1>>, PluginError> {
        Ok(self
            .events
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .subscribe())
    }
    pub fn new(writer: W, events: Arc<Mutex<ConnectorEventDispatcher>>) -> Self {
        Self {
            writer: tokio::sync::Mutex::new(writer),
            events,
            write_incomplete: AtomicBool::new(false),
        }
    }

    pub async fn send_control(
        &self,
        command: &ConnectorControlCommandV1,
    ) -> Result<(), PluginError> {
        let mut frame = zeroize::Zeroizing::new(
            serde_json::to_vec(command).map_err(|_| PluginError::InvalidContract)?,
        );
        if frame.len() >= CONTROL_FRAME_LIMIT
            || decode_control_frame(&frame).is_err()
            || !self
                .events
                .lock()
                .map_err(|_| PluginError::StorageUnavailable)?
                .accepts(command)
        {
            return Err(PluginError::InvalidContract);
        }
        frame.push(b'\n');
        let mut writer = self.writer.lock().await;
        if self.write_incomplete.swap(true, Ordering::AcqRel) {
            return Err(PluginError::ConnectorExited);
        }
        writer
            .write_all(&frame)
            .await
            .map_err(|_| PluginError::ConnectorExited)?;
        writer
            .flush()
            .await
            .map_err(|_| PluginError::ConnectorExited)?;
        self.write_incomplete.store(false, Ordering::Release);
        Ok(())
    }

    pub async fn request_connection(
        &self,
        command: ConnectorControlCommandV1,
        timeout: Duration,
    ) -> Result<ConnectorEventV1, PluginError> {
        let (id, binding) = match &command {
            ConnectorControlCommandV1::EnsureSoftwareConnection {
                operation_id,
                binding,
                ..
            } => (*operation_id, binding.clone()),
            _ => return Err(PluginError::InvalidContract),
        };
        if timeout.is_zero() || timeout > Duration::from_secs(15) {
            return Err(PluginError::InvalidContract);
        }
        let receiver = self
            .events
            .lock()
            .map_err(|_| PluginError::StorageUnavailable)?
            .register(id)?;
        let _pending = PendingCompletion {
            events: self.events.clone(),
            operation_id: id,
        };
        let deadline = tokio::time::Instant::now() + timeout;
        tokio::time::timeout_at(deadline, self.send_control(&command))
            .await
            .map_err(|_| PluginError::ResultUnknown)??;
        match tokio::time::timeout_at(deadline, receiver).await {
            Ok(Ok(event)) => Ok(event),
            Ok(Err(_)) => Err(PluginError::ConnectorExited),
            Err(_) => {
                let cancel = ConnectorControlCommandV1::CancelConnectionCheck {
                    schema_version: 1,
                    operation_id: id,
                    binding,
                };
                let _ =
                    tokio::time::timeout(Duration::from_millis(100), self.send_control(&cancel))
                        .await;
                Err(PluginError::ResultUnknown)
            }
        }
    }
}
