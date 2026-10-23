//! Crash-tolerant JSON snapshots stored as append-only, checksummed lines.
//!
//! EFS-backed application-data directories on some Windows installations reject rename and
//! hard-link publication. Each committed line therefore carries its own checksum and newline
//! terminator; readers retain the latest complete line and writers discard only an incomplete
//! tail before appending the next snapshot.

use std::{
    fs::{self, File, OpenOptions},
    io::{self, Read, Seek, SeekFrom, Write},
    path::Path,
};

use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::Value;

use super::{
    diagnostics::{log_io_failure, StorageStage},
    trust::{canonical_bytes, sha256},
    types::PluginError,
};

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct SnapshotLine {
    schema_version: u32,
    payload_sha256: String,
    payload: Value,
}

/// Appends one complete snapshot to a JSONL file, truncating an unfinished tail left by a crash.
pub(crate) fn append_json_snapshot<T>(
    path: &Path,
    value: &T,
    max_snapshot_bytes: u64,
    max_log_bytes: u64,
) -> Result<(), PluginError>
where
    T: Serialize + DeserializeOwned,
{
    let (_, valid_length) = read_json_snapshot_log::<T>(path, max_snapshot_bytes, max_log_bytes)?;
    let payload = serde_json::to_value(value).map_err(|_| PluginError::InvalidContract)?;
    let payload_bytes = canonical_bytes(&payload)?;
    if payload_bytes.len() as u64 > max_snapshot_bytes {
        return Err(PluginError::InvalidContract);
    }
    let line = SnapshotLine {
        schema_version: 1,
        payload_sha256: sha256(&payload_bytes),
        payload,
    };
    let mut bytes = canonical_bytes(&line)?;
    bytes.push(b'\n');
    if valid_length.saturating_add(bytes.len() as u64) > max_log_bytes {
        return Err(PluginError::StorageUnavailable);
    }

    if let Some(parent) = path.parent() {
        reject_reparse(parent)?;
    }
    reject_reparse_if_exists(path)?;
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .truncate(false)
        .create(true)
        .open(path)
        .map_err(|error| log_io_failure(StorageStage::Open, &error))?;
    file.set_len(valid_length)
        .map_err(|error| log_io_failure(StorageStage::Truncate, &error))?;
    file.seek(SeekFrom::Start(valid_length))
        .map_err(|error| log_io_failure(StorageStage::Seek, &error))?;
    file.write_all(&bytes)
        .map_err(|error| log_io_failure(StorageStage::Write, &error))?;
    file.sync_all()
        .map_err(|error| log_io_failure(StorageStage::Sync, &error))?;
    Ok(())
}

/// Reads the latest complete JSONL snapshot, falling back to a legacy single-JSON file.
pub(crate) fn read_json_snapshot<T>(
    path: &Path,
    legacy_path: Option<&Path>,
    max_snapshot_bytes: u64,
    max_log_bytes: u64,
) -> Result<Option<T>, PluginError>
where
    T: DeserializeOwned,
{
    let (snapshot, _) = read_json_snapshot_log(path, max_snapshot_bytes, max_log_bytes)?;
    if snapshot.is_some() {
        return Ok(snapshot);
    }
    let Some(legacy_path) = legacy_path else {
        return Ok(None);
    };
    if !path_exists(legacy_path)? {
        return Ok(None);
    }
    reject_reparse(legacy_path)?;
    let bytes = read_bounded(legacy_path, max_snapshot_bytes)?;
    serde_json::from_slice(&bytes)
        .map(Some)
        .map_err(|_| PluginError::Tampered)
}

/// Returns the latest committed snapshot and the byte length safe to preserve before appending.
fn read_json_snapshot_log<T>(
    path: &Path,
    max_snapshot_bytes: u64,
    max_log_bytes: u64,
) -> Result<(Option<T>, u64), PluginError>
where
    T: DeserializeOwned,
{
    let mut latest = None;
    let committed = visit_json_snapshots(path, max_snapshot_bytes, max_log_bytes, |snapshot| {
        latest = Some(snapshot);
        Ok(())
    })?;
    Ok((latest, committed))
}

/// Visits checksum-verified complete snapshots without changing the log.
/// Callers collect candidates in memory and act only after this returns Ok.
pub(crate) fn visit_json_snapshots<T>(
    path: &Path,
    max_snapshot_bytes: u64,
    max_log_bytes: u64,
    mut visit: impl FnMut(T) -> Result<(), PluginError>,
) -> Result<u64, PluginError>
where
    T: DeserializeOwned,
{
    if !path_exists(path)? {
        return Ok(0);
    }
    reject_reparse(path)?;
    let bytes = read_bounded(path, max_log_bytes)?;
    let valid_length = bytes
        .iter()
        .rposition(|byte| *byte == b'\n')
        .map_or(0, |index| index as u64 + 1);
    if valid_length == 0 {
        return Ok(0);
    }

    let committed = &bytes[..valid_length as usize - 1];
    if committed.is_empty() {
        return Err(PluginError::Tampered);
    }
    for line in committed.split(|byte| *byte == b'\n') {
        if line.is_empty() {
            return Err(PluginError::Tampered);
        }
        let stored: SnapshotLine =
            serde_json::from_slice(line).map_err(|_| PluginError::Tampered)?;
        if stored.schema_version != 1 {
            return Err(PluginError::Tampered);
        }
        let payload_bytes = canonical_bytes(&stored.payload).map_err(|_| PluginError::Tampered)?;
        if payload_bytes.len() as u64 > max_snapshot_bytes
            || stored.payload_sha256 != sha256(&payload_bytes)
        {
            return Err(PluginError::Tampered);
        }
        let snapshot = serde_json::from_value(stored.payload).map_err(|_| PluginError::Tampered)?;
        visit(snapshot)?;
    }
    Ok(valid_length)
}

fn read_bounded(path: &Path, maximum: u64) -> Result<Vec<u8>, PluginError> {
    let metadata = fs::metadata(path).map_err(|_| PluginError::StorageUnavailable)?;
    if metadata.len() > maximum {
        return Err(PluginError::Tampered);
    }
    let mut bytes = Vec::new();
    File::open(path)
        .map_err(|error| log_io_failure(StorageStage::Read, &error))?
        .take(maximum + 1)
        .read_to_end(&mut bytes)
        .map_err(|error| log_io_failure(StorageStage::Read, &error))?;
    if bytes.len() as u64 > maximum {
        return Err(PluginError::Tampered);
    }
    Ok(bytes)
}

fn path_exists(path: &Path) -> Result<bool, PluginError> {
    match fs::symlink_metadata(path) {
        Ok(_) => Ok(true),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(false),
        Err(_) => Err(PluginError::StorageUnavailable),
    }
}

fn reject_reparse(path: &Path) -> Result<(), PluginError> {
    let metadata = fs::symlink_metadata(path).map_err(|_| PluginError::StorageUnavailable)?;
    if metadata.file_type().is_symlink() {
        return Err(PluginError::Tampered);
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if metadata.file_attributes() & 0x400 != 0 {
            return Err(PluginError::Tampered);
        }
    }
    Ok(())
}

fn reject_reparse_if_exists(path: &Path) -> Result<(), PluginError> {
    match fs::symlink_metadata(path) {
        Ok(_) => reject_reparse(path),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(()),
        Err(_) => Err(PluginError::StorageUnavailable),
    }
}

#[cfg(test)]
mod tests {
    use std::io::Write;
    #[cfg(windows)]
    use std::path::PathBuf;

    use super::{append_json_snapshot, read_json_snapshot};

    #[derive(Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
    struct TestSnapshot {
        revision: u64,
    }

    #[test]
    fn visits_verified_installation_history_without_mutating_an_incomplete_tail() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("records.jsonl");
        append_json_snapshot(&path, &TestSnapshot { revision: 44 }, 1024, 4096).unwrap();
        append_json_snapshot(&path, &TestSnapshot { revision: 45 }, 1024, 4096).unwrap();
        std::fs::OpenOptions::new()
            .append(true)
            .open(&path)
            .unwrap()
            .write_all(br#"{"unfinished":true"#)
            .unwrap();
        let before = std::fs::read(&path).unwrap();
        let mut revisions = Vec::new();
        let committed = super::visit_json_snapshots::<TestSnapshot>(&path, 1024, 4096, |value| {
            revisions.push(value.revision);
            Ok(())
        })
        .unwrap();
        assert_eq!(revisions, [44, 45]);
        assert!(committed > 0 && committed < before.len() as u64);
        assert_eq!(std::fs::read(&path).unwrap(), before);
    }

    #[test]
    fn installation_history_rejects_corruption_before_a_valid_latest_snapshot() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("records.jsonl");
        append_json_snapshot(&path, &TestSnapshot { revision: 44 }, 1024, 4096).unwrap();
        append_json_snapshot(&path, &TestSnapshot { revision: 45 }, 1024, 4096).unwrap();
        let original = std::fs::read_to_string(&path).unwrap();
        // Preserve the second snapshot; corrupt the older payload without
        // changing its checksum. Recovery must validate the entire chain.
        std::fs::write(
            &path,
            original.replacen("\"revision\":44", "\"revision\":43", 1),
        )
        .unwrap();
        assert_eq!(
            super::visit_json_snapshots::<TestSnapshot>(&path, 1024, 4096, |_| Ok(())).unwrap_err(),
            crate::plugins::host::types::PluginError::Tampered
        );
    }

    #[test]
    fn reads_latest_complete_line_and_truncates_an_incomplete_tail_before_append() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("records.jsonl");
        let legacy = directory.path().join("records.json");

        append_json_snapshot(&path, &TestSnapshot { revision: 1 }, 1024, 4096).unwrap();
        append_json_snapshot(&path, &TestSnapshot { revision: 2 }, 1024, 4096).unwrap();
        std::fs::OpenOptions::new()
            .append(true)
            .open(&path)
            .unwrap()
            .write_all(br#"{"schemaVersion":1"#)
            .unwrap();

        assert_eq!(
            read_json_snapshot::<TestSnapshot>(&path, Some(&legacy), 1024, 4096).unwrap(),
            Some(TestSnapshot { revision: 2 })
        );
        append_json_snapshot(&path, &TestSnapshot { revision: 3 }, 1024, 4096).unwrap();
        assert_eq!(
            read_json_snapshot::<TestSnapshot>(&path, Some(&legacy), 1024, 4096).unwrap(),
            Some(TestSnapshot { revision: 3 })
        );
        assert!(std::fs::read(&path)
            .unwrap()
            .windows(br#"{"schemaVersion":1"#.len())
            .all(|window| window != br#"{"schemaVersion":1"#));
    }

    #[test]
    fn rejects_a_corrupt_committed_line() {
        let directory = tempfile::tempdir().unwrap();
        let path = directory.path().join("records.jsonl");
        let legacy = directory.path().join("records.json");
        std::fs::write(
            &path,
            br#"{"schemaVersion":1,"payloadSha256":"sha256:bad","payload":{"revision":1}}"#,
        )
        .unwrap();
        std::fs::OpenOptions::new()
            .append(true)
            .open(&path)
            .unwrap()
            .write_all(b"\n")
            .unwrap();

        assert_eq!(
            read_json_snapshot::<TestSnapshot>(&path, Some(&legacy), 1024, 4096).unwrap_err(),
            crate::plugins::host::types::PluginError::Tampered
        );
    }

    #[test]
    #[cfg(windows)]
    #[ignore = "requires PLUGIN_STORAGE_TEST_PARENT to be an EFS-encrypted journals directory"]
    fn appends_a_snapshot_in_the_configured_efs_journal_directory() {
        use std::os::windows::fs::MetadataExt;

        let directory = PathBuf::from(
            std::env::var_os("PLUGIN_STORAGE_TEST_PARENT")
                .expect("set PLUGIN_STORAGE_TEST_PARENT to the encrypted journals directory"),
        );
        assert!(directory.is_dir());
        assert_ne!(
            std::fs::metadata(&directory).unwrap().file_attributes() & 0x4000,
            0,
            "configured test directory must be EFS-encrypted"
        );
        let path = directory.join(format!(
            ".codex-storage-probe-{}.snapshot",
            uuid::Uuid::new_v4()
        ));
        append_json_snapshot(&path, &TestSnapshot { revision: 6 }, 1024, 4096).unwrap();
        std::fs::OpenOptions::new()
            .append(true)
            .open(&path)
            .unwrap()
            .write_all(br#"{"unfinished":true"#)
            .unwrap();
        let result = append_json_snapshot(&path, &TestSnapshot { revision: 7 }, 1024, 4096);
        let value = read_json_snapshot::<TestSnapshot>(&path, None, 1024, 4096);
        let path_encrypted = std::fs::metadata(&path)
            .map(|metadata| metadata.file_attributes() & 0x4000 != 0)
            .unwrap_or(false);
        let cleanup = match std::fs::remove_file(&path) {
            Ok(()) => Ok(()),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
            Err(error) => Err(error),
        };

        result.unwrap();
        assert_eq!(value.unwrap(), Some(TestSnapshot { revision: 7 }));
        assert!(path_encrypted, "snapshot log must remain EFS-encrypted");
        cleanup.unwrap();
    }
}
