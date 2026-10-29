//! Package-neutral, signed-origin artifact download.

use std::{
    path::{Path, PathBuf},
    sync::atomic::{AtomicBool, Ordering},
    time::{Duration, Instant},
};

use sha2::{Digest, Sha256};
use tokio::io::{AsyncWrite, AsyncWriteExt};

use super::{
    trust::{encode_digest, VerifiedRelease},
    types::PluginError,
};

const CONNECT_TIMEOUT: Duration = Duration::from_secs(10);
const TRANSFER_IDLE_TIMEOUT: Duration = Duration::from_secs(30);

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
    let url = reqwest::Url::parse(location).map_err(|_| PluginError::DownloadRejected)?;
    if url.scheme() != "https"
        || url.host_str() != Some("release-assets.githubusercontent.com")
        || !url.username().is_empty()
        || url.password().is_some()
        || url.fragment().is_some()
        || url.port().is_some_and(|port| port != 443)
        || url.path() == "/"
    {
        return Err(PluginError::DownloadRejected);
    }
    Ok(url)
}

/// The client reads the operator-configured system proxy so that a host which reaches GitHub only
/// through that proxy can still install the signed release. No request carries credentials: the
/// archive origin is fixed by the signed catalog and the only allowed redirect target is the
/// credential-free GitHub release CDN.
///
/// Deterministic tests inject a no-proxy client for their loopback fake origin; the opt-in network
/// smoke is the separate proof for the production system-proxy policy.
pub(crate) fn client() -> Result<reqwest::Client, PluginError> {
    reqwest::Client::builder()
        .redirect(reqwest::redirect::Policy::none())
        // Large signed artifacts may be transferred through a slow but healthy operator proxy.
        // Bound connection and idle-read time instead of imposing a fixed total transfer limit.
        .connect_timeout(CONNECT_TIMEOUT)
        .build()
        .map_err(|_| PluginError::DownloadFailed)
}

pub async fn download(
    verified: &VerifiedRelease,
    directory: &Path,
    cancelled: &AtomicBool,
) -> Result<DownloadedArchive, PluginError> {
    let operation_id = uuid::Uuid::new_v4().to_string();
    download_for_operation(verified, directory, &operation_id, cancelled, None).await
}

pub async fn download_for_operation(
    verified: &VerifiedRelease,
    directory: &Path,
    operation_id: &str,
    cancelled: &AtomicBool,
    progress: Option<&ProgressCallback>,
) -> Result<DownloadedArchive, PluginError> {
    uuid::Uuid::parse_str(operation_id).map_err(|_| PluginError::InvalidContract)?;
    let client = client()?;
    download_with_observer(
        verified,
        directory,
        operation_id,
        cancelled,
        progress,
        &client,
    )
    .await
}

pub type ProgressCallback = dyn Fn(u64, u64) + Send + Sync;

async fn download_with_observer(
    verified: &VerifiedRelease,
    directory: &Path,
    operation_id: &str,
    cancelled: &AtomicBool,
    progress: Option<&ProgressCallback>,
    client: &reqwest::Client,
) -> Result<DownloadedArchive, PluginError> {
    if cancelled.load(Ordering::Acquire) {
        return Err(PluginError::OperationCancelled);
    }
    let mut response = tokio::time::timeout(
        TRANSFER_IDLE_TIMEOUT,
        client.get(verified.archive_url()).send(),
    )
    .await
    .map_err(|_| PluginError::DownloadFailed)?
    .map_err(|_| PluginError::DownloadFailed)?;
    if response.status() == reqwest::StatusCode::FOUND {
        // GitHub release assets require one explicit CDN hop. Recheck the origin and construct a
        // fresh credential-free request; reqwest never follows redirects.
        let location = response
            .headers()
            .get(reqwest::header::LOCATION)
            .and_then(|value| value.to_str().ok())
            .ok_or(PluginError::DownloadRejected)?;
        response = tokio::time::timeout(
            TRANSFER_IDLE_TIMEOUT,
            client.get(validated_release_redirect(location)?).send(),
        )
        .await
        .map_err(|_| PluginError::DownloadFailed)?
        .map_err(|_| PluginError::DownloadFailed)?;
    }
    if !response.status().is_success() {
        return Err(PluginError::DownloadRejected);
    }
    if response
        .content_length()
        .is_some_and(|length| length != verified.archive_length())
    {
        return Err(PluginError::DownloadRejected);
    }
    let path = directory.join(format!("{operation_id}.zip"));
    let owned: DownloadedArchive;
    let mut output = tokio::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
        .await
        .map_err(|_| PluginError::StorageUnavailable)?;
    owned = DownloadedArchive { path };
    verify_response_body(&mut response, verified, &mut output, cancelled, progress).await?;
    output
        .sync_all()
        .await
        .map_err(|_| PluginError::StorageUnavailable)?;
    drop(output);
    Ok(owned)
}

/// A response that arrived but cannot be read to the end is an unusable origin response, not a
/// transport failure: the status and length were already accepted. A timeout is different, because
/// then no usable transfer evidence exists at all.
fn chunk_error(error: reqwest::Error) -> PluginError {
    if !error.is_timeout() && (error.is_body() || error.is_decode()) {
        PluginError::DownloadRejected
    } else {
        PluginError::DownloadFailed
    }
}

/// Streams the response into `output` and proves the bytes are the signed artifact.
///
/// The three public outcomes stay distinguishable: a response that cannot be read at all (including
/// a timeout) is a plain download failure, an oversized or cut-short body is a rejected origin, and
/// readable bytes of the signed length that fail the signature are an artifact mismatch.
async fn verify_response_body<W: AsyncWrite + Unpin>(
    response: &mut reqwest::Response,
    verified: &VerifiedRelease,
    output: &mut W,
    cancelled: &AtomicBool,
    progress: Option<&ProgressCallback>,
) -> Result<(), PluginError> {
    let expected = verified.archive_length();
    let mut total = 0_u64;
    let mut digest = Sha256::new();
    let mut last_report = Instant::now() - Duration::from_secs(1);
    loop {
        let chunk = tokio::time::timeout(TRANSFER_IDLE_TIMEOUT, response.chunk())
            .await
            .map_err(|_| PluginError::DownloadFailed)?
            .map_err(chunk_error)?;
        let Some(chunk) = chunk else {
            break;
        };
        if cancelled.load(Ordering::Acquire) {
            return Err(PluginError::OperationCancelled);
        }
        total += chunk.len() as u64;
        if total > expected {
            return Err(PluginError::DownloadRejected);
        }
        digest.update(&chunk);
        output
            .write_all(&chunk)
            .await
            .map_err(|_| PluginError::StorageUnavailable)?;
        if let Some(progress) = progress {
            if total == chunk.len() as u64
                || total == expected
                || last_report.elapsed() >= Duration::from_millis(250)
            {
                progress(total, expected);
                last_report = Instant::now();
            }
        }
    }
    if total != expected || encode_digest(&digest.finalize()) != verified.archive_digest() {
        return Err(PluginError::ArtifactMismatch);
    }
    if let Some(progress) = progress {
        progress(total, expected);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use std::{
        io::{Read, Write},
        net::{TcpListener, TcpStream},
        sync::{Arc, Mutex},
    };

    use ed25519_dalek::{Signer, SigningKey};
    use serde_json::json;

    use super::*;
    use crate::plugins::host::{
        catalog::{ArchiveV1, SignedReleaseV1},
        trust::{canonical_bytes, sha256, PublisherTrust},
        types::{valid_digest, ReleaseManifestV1},
    };

    const BODY: &[u8] = b"signed-connector-archive";
    /// Same byte length as `BODY`, different content: only the signature can tell them apart.
    const OTHER_BODY: &[u8] = b"signed-connector-archivX";

    fn test_client() -> reqwest::Client {
        reqwest::Client::builder()
            .redirect(reqwest::redirect::Policy::none())
            .no_proxy()
            .build()
            .expect("build direct loopback test client")
    }

    async fn download_with_client(
        verified: &VerifiedRelease,
        directory: &Path,
        cancelled: &AtomicBool,
        client: &reqwest::Client,
    ) -> Result<DownloadedArchive, PluginError> {
        let operation_id = uuid::Uuid::new_v4().to_string();
        download_with_observer(verified, directory, &operation_id, cancelled, None, client).await
    }

    /// Signs a release whose archive bytes are exactly `body`, using a test-only publisher key.
    ///
    /// The unit tests must describe their own bytes, which invalidates the production signature, so
    /// they build their own trust root rather than weakening the production one.
    fn verified_release(body: &[u8]) -> VerifiedRelease {
        let manifest = ReleaseManifestV1::decode(
            &canonical_bytes(&json!({
                "manifestSchemaVersion": 1,
                "packageId": "dlubal-rfem",
                "pluginVersion": "0.1.0",
                "releaseSequence": 1,
                "artifactVariantId": "windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13",
                "platform": {"os": "windows", "architecture": "x86_64"},
                "hostContract": {"min": 1, "max": 1},
                "agentContract": {"min": 1, "max": 1},
                "startupEnvelopeVersion": 1,
                "entrypoint": "runtime/python/python.exe",
                "module": "dlubal_rfem_mcp.managed_bootstrap",
                "components": [{"kind": "connector", "id": "dlubal-rfem"}],
                "mcp": {"transport": "streamable-http", "path": "/mcp"},
                "software": {
                    "product": "dlubal-rfem",
                    "major": 6,
                    "supportedBuilds": ["6.14.0013.249"]
                },
                "adapter": {"distribution": "dlubal.api", "version": "2.14.13"},
                "connectorBuildId": format!("sha256:{}", "a".repeat(64)),
                "toolCatalogDigest": format!("sha256:{}", "b".repeat(64)),
                "configurationSchemaVersion": 1,
                "filesDigest": format!("sha256:{}", "c".repeat(64)),
                "sbomDigest": format!("sha256:{}", "d".repeat(64))
            }))
            .expect("canonical manifest"),
        )
        .expect("valid manifest");
        let key = SigningKey::from_bytes(&[9; 32]);
        let trust =
            PublisherTrust::new([("test-publisher".into(), key.verifying_key().to_bytes())]);
        let mut signed = SignedReleaseV1 {
            release: manifest,
            archive: ArchiveV1 {
                // The signed metadata must name the canonical asset URL; the loopback rewrite that
                // keeps the tests offline happens after verification, on the verified value only.
                url: "https://github.com/XIAOYUGAN666/opendesign-plugin-releases/releases/download/plugin-dlubal-rfem-v0.1.0/dlubal-rfem-0.1.0-windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13.zip".into(),
                byte_length: body.len() as u64,
                sha256: sha256(body),
            },
            publisher_key_id: "test-publisher".into(),
            not_before: 1,
            expires_at: 9999,
            revoked: false,
            signature: String::new(),
        };
        signed.signature = key
            .sign(&signed.signing_bytes().expect("signing bytes"))
            .to_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect();
        assert!(valid_digest(&signed.archive.sha256));
        trust.verify(&signed, 10, None).expect("verified release")
    }

    fn write_response(stream: &mut TcpStream, status: &str, declared: u64, body: &[u8]) {
        let header =
            format!("HTTP/1.1 {status}\r\nContent-Length: {declared}\r\nConnection: close\r\n\r\n");
        let _ = stream.write_all(header.as_bytes());
        let _ = stream.write_all(body);
        let _ = stream.flush();
    }

    /// Serves `connections` sequential requests with `respond`, where `respond` receives the
    /// requested path. Accept is bounded per connection so a client that never arrives fails the
    /// test instead of hanging it, while a slow parallel test binary still has room to connect.
    fn spawn_server(
        connections: usize,
        respond: impl Fn(&str, &mut TcpStream) + Send + 'static,
    ) -> (u16, std::thread::JoinHandle<bool>) {
        let listener = TcpListener::bind("127.0.0.1:0").expect("bind loopback");
        let port = listener.local_addr().expect("local address").port();
        listener
            .set_nonblocking(true)
            .expect("non-blocking listener");
        let handle = std::thread::spawn(move || {
            for _ in 0..connections {
                let deadline = std::time::Instant::now() + Duration::from_secs(60);
                let mut accepted = None;
                while std::time::Instant::now() < deadline {
                    match listener.accept() {
                        Ok(connection) => {
                            accepted = Some(connection.0);
                            break;
                        }
                        Err(error) if error.kind() == std::io::ErrorKind::WouldBlock => {
                            std::thread::sleep(Duration::from_millis(5));
                        }
                        Err(error) => {
                            eprintln!("test loopback accept failed: {error}");
                            return false;
                        }
                    }
                }
                let Some(mut stream) = accepted else {
                    eprintln!("test loopback accept deadline elapsed");
                    return false;
                };
                // Windows can inherit the listener's non-blocking mode on accepted sockets. The
                // request read below intentionally uses a bounded blocking timeout so the fixture
                // is deterministic across platforms.
                stream
                    .set_nonblocking(false)
                    .expect("blocking accepted stream");
                stream
                    .set_read_timeout(Some(Duration::from_secs(30)))
                    .expect("read timeout");
                let mut request = [0_u8; 2048];
                let read = match stream.read(&mut request) {
                    Ok(read) => read,
                    Err(error) => {
                        eprintln!("test loopback request read failed: {error}");
                        return false;
                    }
                };
                let head = String::from_utf8_lossy(&request[..read]).into_owned();
                let path = head
                    .lines()
                    .next()
                    .and_then(|line| line.split_whitespace().nth(1))
                    .unwrap_or("/")
                    .to_string();
                respond(&path, &mut stream);
            }
            true
        });
        (port, handle)
    }

    async fn download_from(port: u16, body: &[u8]) -> (Result<(), PluginError>, bool) {
        let mut release = verified_release(body);
        release.set_archive_url_for_test(format!("http://127.0.0.1:{port}/archive.zip"));
        let directory = tempfile::tempdir().expect("temp directory");
        let client = test_client();
        let result =
            download_with_client(&release, directory.path(), &AtomicBool::new(false), &client)
                .await
                .map(|_| ());
        let leftovers = std::fs::read_dir(directory.path())
            .expect("read download directory")
            .count();
        (result, leftovers == 0)
    }

    #[test]
    fn only_the_explicit_credential_free_github_release_cdn_can_be_followed() {
        assert!(validated_release_redirect(
            "https://release-assets.githubusercontent.com/asset?signature=public-signed-url"
        )
        .is_ok());
        for url in [
            "http://release-assets.githubusercontent.com/asset",
            "https://user@release-assets.githubusercontent.com/asset",
            "https://release-assets.githubusercontent.com.attacker.example/asset",
            "https://127.0.0.1/asset",
            "https://release-assets.githubusercontent.com:8443/asset",
            "https://release-assets.githubusercontent.com/asset#fragment",
        ] {
            assert_eq!(
                validated_release_redirect(url).err(),
                Some(PluginError::DownloadRejected),
                "unexpected redirect decision for {url}"
            );
        }
    }

    #[tokio::test]
    async fn a_matching_response_is_written_and_verified() {
        let (port, server) = spawn_server(1, |_, stream| {
            write_response(stream, "200 OK", BODY.len() as u64, BODY);
        });
        let (result, cleaned) = download_from(port, BODY).await;
        assert!(server.join().expect("server thread"));
        assert_eq!(result.err(), None);
        assert!(
            cleaned,
            "the verified archive is removed with the operation"
        );
    }

    #[tokio::test]
    async fn reports_bounded_monotonic_signed_byte_progress() {
        let (port, server) = spawn_server(1, |_, stream| {
            write_response(stream, "200 OK", BODY.len() as u64, BODY);
        });
        let mut release = verified_release(BODY);
        release.set_archive_url_for_test(format!("http://127.0.0.1:{port}/archive.zip"));
        let directory = tempfile::tempdir().expect("temp directory");
        let client = test_client();
        let progress = Arc::new(Mutex::new(Vec::new()));
        let observed = Arc::clone(&progress);
        let callback = move |completed: u64, total: u64| {
            observed
                .lock()
                .expect("progress lock")
                .push((completed, total));
        };
        let operation_id = uuid::Uuid::new_v4().to_string();
        let result = download_with_observer(
            &release,
            directory.path(),
            &operation_id,
            &AtomicBool::new(false),
            Some(&callback),
            &client,
        )
        .await;
        assert!(server.join().expect("server thread"));
        assert!(result.is_ok());
        let progress = progress.lock().expect("progress lock").clone();
        assert!(!progress.is_empty());
        assert!(progress.windows(2).all(|values| values[0].0 <= values[1].0));
        assert!(progress
            .iter()
            .all(|(completed, total)| *completed <= *total && *total == BODY.len() as u64));
        assert_eq!(
            progress.last(),
            Some(&(BODY.len() as u64, BODY.len() as u64))
        );
    }

    #[tokio::test]
    async fn an_unreachable_origin_is_a_download_failure() {
        // Port 1 on loopback has no listener; the request never produces a response.
        let mut release = verified_release(BODY);
        release.set_archive_url_for_test("http://127.0.0.1:1/archive.zip".into());
        let directory = tempfile::tempdir().expect("temp directory");
        let client = test_client();
        let result =
            download_with_client(&release, directory.path(), &AtomicBool::new(false), &client)
                .await
                .map(|_| ());
        assert_eq!(result.err(), Some(PluginError::DownloadFailed));
    }

    #[tokio::test]
    async fn a_body_of_the_wrong_size_never_becomes_an_archive() {
        // Every case must be decided by the rule that actually fires: an unacceptable status or a
        // content length that disagrees with the signed release is a rejected response, while
        // readable bytes of the announced length that fail the signature are an artifact mismatch.
        for (status, declared, body, expected) in [
            (
                "500 Internal Server Error",
                BODY.len() as u64,
                BODY,
                PluginError::DownloadRejected,
            ),
            (
                "404 Not Found",
                BODY.len() as u64,
                BODY,
                PluginError::DownloadRejected,
            ),
            (
                "200 OK",
                BODY.len() as u64 + 1,
                BODY,
                PluginError::DownloadRejected,
            ),
            (
                "200 OK",
                (BODY.len() * 2) as u64,
                BODY,
                PluginError::DownloadRejected,
            ),
            // Same announced length as the signed release, different bytes.
            (
                "200 OK",
                OTHER_BODY.len() as u64,
                OTHER_BODY,
                PluginError::ArtifactMismatch,
            ),
        ] {
            let (port, server) = spawn_server(1, move |_, stream| {
                write_response(stream, status, declared, body);
            });
            let (result, cleaned) = download_from(port, BODY).await;
            assert!(server.join().expect("server thread"));
            assert_eq!(
                result.err(),
                Some(expected),
                "status {status}, declared {declared}"
            );
            assert!(cleaned, "a rejected download keeps no partial file");
        }
    }

    #[tokio::test]
    async fn a_body_cut_short_at_the_length_it_announced_is_rejected() {
        let (port, server) = spawn_server(1, |_, stream| {
            write_response(stream, "200 OK", BODY.len() as u64, &BODY[..BODY.len() - 1]);
        });
        let (result, cleaned) = download_from(port, BODY).await;
        assert!(server.join().expect("server thread"));
        assert_eq!(result.err(), Some(PluginError::DownloadRejected));
        assert!(cleaned);
    }

    #[tokio::test]
    async fn a_disallowed_redirect_is_rejected_before_it_is_followed() {
        // The followed hop must be the credential-free GitHub release CDN. A local origin that
        // redirects a test elsewhere is refused by policy, and the request is never re-sent.
        let (port, server) = spawn_server(1, |_, stream| {
            let response = "HTTP/1.1 302 Found\r\nLocation: http://127.0.0.1:9/elsewhere.zip\r\nContent-Length: 0\r\nConnection: close\r\n\r\n";
            let _ = stream.write_all(response.as_bytes());
            let _ = stream.flush();
        });
        let (result, cleaned) = download_from(port, BODY).await;
        assert!(server.join().expect("server thread"));
        assert_eq!(result.err(), Some(PluginError::DownloadRejected));
        assert!(cleaned);
    }
}
