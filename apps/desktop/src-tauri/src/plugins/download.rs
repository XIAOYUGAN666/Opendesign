use std::{
    path::{Path, PathBuf},
    sync::atomic::{AtomicBool, Ordering},
    time::Duration,
};

use sha2::{Digest, Sha256};
use tokio::io::AsyncWriteExt;

use super::{
    trust::{encode_digest, VerifiedRelease},
    types::PluginError,
};

pub struct DownloadedArchive {
    path: PathBuf,
}

impl DownloadedArchive {
    pub fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for DownloadedArchive {
    fn drop(&mut self) {
        let _ = std::fs::remove_file(&self.path);
    }
}

pub fn validated_release_redirect(location: &str) -> Result<reqwest::Url, PluginError> {
    let url = reqwest::Url::parse(location).map_err(|_| PluginError::DownloadFailed)?;
    if url.scheme() != "https"
        || url.host_str() != Some("release-assets.githubusercontent.com")
        || !url.username().is_empty()
        || url.password().is_some()
        || url.fragment().is_some()
        || url.port().is_some_and(|port| port != 443)
        || url.path() == "/"
    {
        return Err(PluginError::DownloadFailed);
    }
    Ok(url)
}

pub async fn download(
    verified: &VerifiedRelease,
    directory: &Path,
    cancelled: &AtomicBool,
) -> Result<DownloadedArchive, PluginError> {
    let client = reqwest::Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .connect_timeout(Duration::from_secs(10))
        .timeout(Duration::from_secs(120))
        .build()
        .map_err(|_| PluginError::DownloadFailed)?;
    if cancelled.load(Ordering::Acquire) {
        return Err(PluginError::OperationCancelled);
    }
    let mut response = client
        .get(verified.archive_url())
        .send()
        .await
        .map_err(|_| PluginError::DownloadFailed)?;
    if response.status().is_redirection() {
        // GitHub release assets require one explicit CDN hop. Recheck the origin and
        // construct a fresh credential-free request; reqwest never follows redirects.
        let location = response
            .headers()
            .get(reqwest::header::LOCATION)
            .and_then(|value| value.to_str().ok())
            .ok_or(PluginError::DownloadFailed)?;
        response = client
            .get(validated_release_redirect(location)?)
            .send()
            .await
            .map_err(|_| PluginError::DownloadFailed)?;
    }
    if response.status() != reqwest::StatusCode::OK
        || response
            .content_length()
            .is_some_and(|length| length != verified.archive_length())
    {
        return Err(PluginError::ArtifactMismatch);
    }
    let path = directory.join(format!("{}.zip", uuid::Uuid::new_v4()));
    let owned: DownloadedArchive;
    let mut output = tokio::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
        .await
        .map_err(|_| PluginError::StorageUnavailable)?;
    owned = DownloadedArchive { path };
    let mut total = 0_u64;
    let mut digest = Sha256::new();
    while let Some(chunk) = response
        .chunk()
        .await
        .map_err(|_| PluginError::DownloadFailed)?
    {
        if cancelled.load(Ordering::Acquire) {
            return Err(PluginError::OperationCancelled);
        }
        total += chunk.len() as u64;
        if total > verified.archive_length() {
            return Err(PluginError::ArtifactMismatch);
        }
        digest.update(&chunk);
        output
            .write_all(&chunk)
            .await
            .map_err(|_| PluginError::StorageUnavailable)?;
    }
    output
        .sync_all()
        .await
        .map_err(|_| PluginError::StorageUnavailable)?;
    drop(output);
    if total != verified.archive_length() {
        return Err(PluginError::ArtifactMismatch);
    }
    if encode_digest(&digest.finalize()) != verified.archive_digest() {
        return Err(PluginError::ArtifactMismatch);
    }
    Ok(owned)
}
