//! Audited RFEM releases whose fixed connection diagnostic uses only Service RPCs.
//!
//! This is a cost guard, not release authentication or execution authority.
//! The installed package must still pass the Host's normal signature, inventory,
//! software identity, Agent maintenance and generation checks before a probe.

use crate::plugins::host::types::ReleaseManifestV1;

// RFEM 0.1.1 / dlubal.api 2.14.13: the signed installed payload was audited
// with tests/test_connection_service_contract.py against an isolated gRPC peer.
const ARCHIVE: &str = "sha256:4aa905b4896f97a2e80135238472344668d0eeff74d6b586b2450050b76afbe3";
const FILES: &str = "sha256:8a8d2d1a538ef7fb6f413d17d573a3ce89aec7cfa50f6f2f2c664600a5de2b8f";
const PROVIDER: &str = "sha256:281dcd95c59b3eaf140ae8c295280caba0e3ad41cb8a69ca8e246e572a56e76b";
// RFEM 0.1.2 was audited against the installed embedded runtime and isolated gRPC peer.
const ARCHIVE_012: &str = "sha256:e7b1835cdc073c1a072566711fdd18f2434076700e144cd85caba43b8dd1ff2f";
const FILES_012: &str = "sha256:1609247946dadc832512607880da8d6103fb642abb22ccc55464e6a2aa2fa067";
const PROVIDER_012: &str = "sha256:425194350db50739f8c882df54bb88c64741a8deaeb915d25dd07c065060e12e";

pub fn allows_automatic_verification(release: &ReleaseManifestV1, archive_digest: &str) -> bool {
    release.package_id == "dlubal-rfem"
        && release.adapter.distribution == "dlubal.api"
        && release.adapter.version == "2.14.13"
        && ((release.plugin_version == semver::Version::new(0, 1, 1)
            && release.release_sequence == 2
            && release.provider_build_id == PROVIDER
            && release.files_digest == FILES
            && archive_digest == ARCHIVE)
            || (release.plugin_version == semver::Version::new(0, 1, 2)
                && release.release_sequence == 3
                && release.provider_build_id == PROVIDER_012
                && release.files_digest == FILES_012
                && archive_digest == ARCHIVE_012))
}
