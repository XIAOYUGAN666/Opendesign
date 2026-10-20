//! Opt-in acceptance for the real signed release download over the host network.
//!
//! The deterministic suite uses a loopback fake origin, so it cannot show that the system proxy is
//! honoured on a host where GitHub is only reachable through it. Run explicitly:
//!
//! ```powershell
//! cd apps\desktop\src-tauri
//! $env:PLUGIN_DOWNLOAD_NETWORK_SMOKE = "1"
//! cargo test --test plugin_download_network -- --ignored --nocapture
//! ```
//!
//! It streams the ~164 MiB release into a temporary directory and asserts the signed digest. It
//! writes no production state.

use std::sync::atomic::AtomicBool;

use desktop_core::plugins::host::{
    catalog::SignedReleaseV1, download::download, trust::PublisherTrust,
};

#[tokio::test]
#[ignore = "downloads the real release over the network; opt in with PLUGIN_DOWNLOAD_NETWORK_SMOKE=1"]
async fn the_signed_release_downloads_over_the_host_network() {
    if std::env::var("PLUGIN_DOWNLOAD_NETWORK_SMOKE").as_deref() != Ok("1") {
        eprintln!("PLUGIN_DOWNLOAD_NETWORK_SMOKE is not 1; skipping");
        return;
    }
    let release: SignedReleaseV1 = serde_json::from_slice(include_bytes!(
        "fixtures/plugins/publisher-current.rfem.json"
    ))
    .expect("current signed receipt; run only after final Stable publication approval");
    let verified = PublisherTrust::production()
        .verify(&release, release.not_before + 1, None)
        .expect("verified release");
    let directory = tempfile::tempdir().expect("temp directory");
    let archive = download(&verified, directory.path(), &AtomicBool::new(false))
        .await
        .expect("download the signed release");
    let metadata = std::fs::metadata(archive.path()).expect("read downloaded archive");
    assert_eq!(metadata.len(), verified.archive_length());
}
