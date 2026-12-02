use std::fs::{File, OpenOptions};
use std::path::Path;
use std::sync::{Mutex, MutexGuard};

use rusqlite::{Connection, OptionalExtension, params};

use crate::protocol::{ExecutionEvent, ExecutionId, ExecutionState, ExecutionUpdate};

#[derive(Debug, thiserror::Error)]
pub enum ReceiptError {
    #[error("execution receipt storage is unavailable")]
    Storage,
    #[error("this execution identity is already bound to another operation")]
    Conflict,
    #[error("execution receipt is not active")]
    Inactive,
}

impl From<rusqlite::Error> for ReceiptError {
    fn from(_: rusqlite::Error) -> Self {
        Self::Storage
    }
}

pub struct Receipts {
    connection: Mutex<Connection>,
    _owner_lock: File,
}

impl Receipts {
    pub fn open(directory: &Path) -> Result<Self, ReceiptError> {
        let owner_lock = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(directory.join("execution-owner.lock"))
            .map_err(|_| ReceiptError::Storage)?;
        owner_lock.try_lock().map_err(|_| ReceiptError::Storage)?;
        let connection = Connection::open(directory.join("execution.sqlite3"))?;
        connection.execute_batch(
            "PRAGMA synchronous = FULL;
             CREATE TABLE IF NOT EXISTS executions (
                 id TEXT PRIMARY KEY, action TEXT NOT NULL, state TEXT NOT NULL,
                 cursor INTEGER NOT NULL, exit_code INTEGER
             );
             CREATE TABLE IF NOT EXISTS events (
                 execution_id TEXT NOT NULL, cursor INTEGER NOT NULL, payload TEXT NOT NULL,
                 PRIMARY KEY (execution_id, cursor)
             );
             CREATE TABLE IF NOT EXISTS network_decisions (
                 execution_id TEXT NOT NULL, request_id TEXT NOT NULL, allowed INTEGER NOT NULL,
                 PRIMARY KEY (execution_id, request_id)
             );
             UPDATE executions SET state = 'unknown', cursor = cursor + 1
                 WHERE state IN ('running', 'waiting');",
        )?;
        Ok(Self {
            connection: Mutex::new(connection),
            _owner_lock: owner_lock,
        })
    }

    fn connection(&self) -> Result<MutexGuard<'_, Connection>, ReceiptError> {
        self.connection.lock().map_err(|_| ReceiptError::Storage)
    }

    /// Claim the ID durably before launching a process or mutating a file.
    pub fn claim(&self, id: &ExecutionId, action_fingerprint: &str) -> Result<bool, ReceiptError> {
        let mut connection = self.connection()?;
        let transaction = connection.transaction()?;
        let id = id.to_string();
        let stored: Option<String> = transaction
            .query_row(
                "SELECT action FROM executions WHERE id = ?1",
                [&id],
                |row| row.get(0),
            )
            .optional()?;
        if let Some(stored) = stored {
            return if stored == action_fingerprint {
                Ok(false)
            } else {
                Err(ReceiptError::Conflict)
            };
        }
        transaction.execute(
            "INSERT INTO executions (id, action, state, cursor) VALUES (?1, ?2, 'running', 1)",
            params![id, action_fingerprint],
        )?;
        transaction.commit()?;
        Ok(true)
    }

    pub fn finish(
        &self,
        id: &ExecutionId,
        state: ExecutionState,
        exit_code: Option<i32>,
    ) -> Result<(), ReceiptError> {
        let terminal = match state {
            ExecutionState::Succeeded => "succeeded",
            ExecutionState::Failed => "failed",
            ExecutionState::Rejected => "rejected",
            ExecutionState::Cancelled => "cancelled",
            ExecutionState::Unknown => "unknown",
            _ => return Err(ReceiptError::Inactive),
        };
        let count = self.connection()?.execute(
            "UPDATE executions SET state = ?2, exit_code = ?3, cursor = cursor + 1
             WHERE id = ?1 AND state IN ('running', 'waiting')",
            params![id.to_string(), terminal, exit_code],
        )?;
        if count == 1 {
            Ok(())
        } else {
            Err(ReceiptError::Inactive)
        }
    }

    pub fn post_event(
        &self,
        id: &ExecutionId,
        event: &ExecutionEvent,
    ) -> Result<u64, ReceiptError> {
        let mut connection = self.connection()?;
        let transaction = connection.transaction()?;
        let new_state =
            matches!(event, ExecutionEvent::NetworkApprovalRequired { .. }).then_some("waiting");
        let cursor: Option<i64> = transaction
            .query_row(
                "UPDATE executions SET cursor = cursor + 1, state = COALESCE(?2, state)
             WHERE id = ?1 AND state IN ('running', 'waiting') RETURNING cursor",
                params![id.to_string(), new_state],
                |row| row.get(0),
            )
            .optional()?;
        let cursor = cursor.ok_or(ReceiptError::Inactive)?;
        let json = serde_json::to_string(event).map_err(|_| ReceiptError::Storage)?;
        transaction.execute(
            "INSERT INTO events VALUES (?1, ?2, ?3)",
            params![id.to_string(), cursor, json],
        )?;
        transaction.commit()?;
        u64::try_from(cursor).map_err(|_| ReceiptError::Storage)
    }

    pub fn get(&self, id: &ExecutionId) -> Result<Option<ExecutionUpdate>, ReceiptError> {
        self.get_after(id, None)
    }

    pub(crate) fn record_network_decision(
        &self,
        id: &ExecutionId,
        request_id: uuid::Uuid,
        allowed: bool,
        all_resolved: bool,
    ) -> Result<(), ReceiptError> {
        let mut connection = self.connection()?;
        let transaction = connection.transaction()?;
        let key = id.to_string();
        let inserted = transaction.execute(
            "INSERT INTO network_decisions (execution_id, request_id, allowed)
             SELECT id, ?2, ?3 FROM executions WHERE id = ?1 AND state = 'waiting'",
            params![key, request_id.to_string(), allowed],
        )?;
        if inserted != 1 {
            return Err(ReceiptError::Inactive);
        }
        if all_resolved {
            transaction.execute(
                "UPDATE executions SET state = 'running', cursor = cursor + 1 WHERE id = ?1",
                [key],
            )?;
        }
        transaction.commit()?;
        Ok(())
    }

    pub fn get_after(
        &self,
        id: &ExecutionId,
        after: Option<u64>,
    ) -> Result<Option<ExecutionUpdate>, ReceiptError> {
        let connection = self.connection()?;
        let key = id.to_string();
        let record = connection
            .query_row(
                "SELECT state, cursor, exit_code FROM executions WHERE id = ?1",
                [&key],
                |row| Ok((row.get::<_, String>(0)?, row.get::<_, i64>(1)?, row.get(2)?)),
            )
            .optional()?;
        let Some((state, mut cursor, exit_code)) = record else {
            return Ok(None);
        };
        let state = match state.as_str() {
            "running" => ExecutionState::Running,
            "waiting" => ExecutionState::Waiting,
            "succeeded" => ExecutionState::Succeeded,
            "failed" => ExecutionState::Failed,
            "rejected" => ExecutionState::Rejected,
            "cancelled" => ExecutionState::Cancelled,
            "unknown" => ExecutionState::Unknown,
            _ => return Err(ReceiptError::Storage),
        };
        let event = if let Some(after) = after.and_then(|value| i64::try_from(value).ok()) {
            let event = connection
                .query_row(
                    "SELECT cursor, payload FROM events WHERE execution_id = ?1 AND cursor > ?2
                 AND NOT EXISTS (
                   SELECT 1 FROM network_decisions WHERE execution_id = ?1
                   AND request_id = json_extract(events.payload, '$.requestId')
                 ) ORDER BY cursor LIMIT 1",
                    params![key, after],
                    |row| Ok((row.get(0)?, row.get::<_, String>(1)?)),
                )
                .optional()?;
            match event {
                Some((event_cursor, payload)) => {
                    cursor = event_cursor;
                    Some(serde_json::from_str(&payload).map_err(|_| ReceiptError::Storage)?)
                }
                None => None,
            }
        } else {
            None
        };
        let cursor = u64::try_from(cursor).map_err(|_| ReceiptError::Storage)?;
        Ok(Some(ExecutionUpdate {
            execution_id: id.clone(),
            state,
            cursor,
            event,
            exit_code,
        }))
    }
}
