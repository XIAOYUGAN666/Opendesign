//! Redacted diagnostics for plugin installation I/O failures.

use std::io;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum StorageStage {
    Open,
    Read,
    Truncate,
    Seek,
    Write,
    Sync,
}

impl StorageStage {
    const fn label(self) -> &'static str {
        match self {
            Self::Open => "hostSnapshotOpen",
            Self::Read => "hostSnapshotRead",
            Self::Truncate => "hostSnapshotTruncate",
            Self::Seek => "hostSnapshotSeek",
            Self::Write => "hostSnapshotWrite",
            Self::Sync => "hostSnapshotSync",
        }
    }
}

pub(crate) fn format_io_diagnostic(stage: StorageStage, error: &io::Error) -> String {
    let os_error = error
        .raw_os_error()
        .map_or_else(|| "none".to_owned(), |code| code.to_string());
    format!(
        "[plugins][install][storage] stage={} kind={:?} osError={os_error}",
        stage.label(),
        error.kind()
    )
}

pub(crate) fn log_io_failure(stage: StorageStage, error: &io::Error) -> super::types::PluginError {
    eprintln!("{}", format_io_diagnostic(stage, error));
    super::types::PluginError::StorageUnavailable
}

#[cfg(test)]
mod tests {
    use std::io::{self, ErrorKind};

    use super::*;

    #[test]
    fn storage_diagnostic_reports_only_stage_kind_and_numeric_os_error() {
        let error = io::Error::from_raw_os_error(5);
        let actual = format_io_diagnostic(StorageStage::Open, &error);

        assert_eq!(
            actual,
            format!(
                "[plugins][install][storage] stage=hostSnapshotOpen kind={:?} osError=5",
                error.kind()
            )
        );
    }

    #[test]
    fn diagnostic_never_includes_os_error_text_or_paths() {
        let error = io::Error::new(ErrorKind::PermissionDenied, "C:\\private\\credential.txt");
        let actual = format_io_diagnostic(StorageStage::Write, &error);

        assert_eq!(
            actual,
            "[plugins][install][storage] stage=hostSnapshotWrite kind=PermissionDenied osError=none"
        );
        assert!(!actual.contains("credential.txt"));
    }
}
