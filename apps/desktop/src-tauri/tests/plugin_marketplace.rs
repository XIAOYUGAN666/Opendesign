use desktop_core::plugins::host::{
    catalog::{CatalogV1, SignedReleaseV1},
    trust::PublisherTrust,
};
use ed25519_dalek::{Signer, SigningKey};
#[path = "fixtures/plugins/mod.rs"]
mod fixtures;
fn signed() -> SignedReleaseV1 {
    let mut r = fixtures::unified::fixture_signed_release();
    r.release.startup_envelope_version = 2;
    r.signature = SigningKey::from_bytes(&[9; 32])
        .sign(&r.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect();
    r
}
#[test]
fn startup2_receipt_preserves_original_signed_bytes() {
    let r = signed();
    let trust = PublisherTrust::new([(
        "internal-fixture-only".into(),
        SigningKey::from_bytes(&[9; 32]).verifying_key().to_bytes(),
    )]);
    assert!(
        trust.verify(&r, 100, None).is_ok(),
        "actual startup2 receipt must authenticate without rewriting signed bytes"
    );
}
#[test]
fn authenticated_old_tombstone_and_new_active_archive_are_distinct_bindings() {
    let mut old = fixtures::unified::fixture_signed_release();
    old.revoked = true;
    let mut active = old.clone();
    active.revoked = false;
    active.archive.sha256 = format!("sha256:{}", "f".repeat(64));
    let raw = serde_json::to_vec(&CatalogV1 {
        catalog_schema_version: 1,
        releases: vec![old, active],
    })
    .unwrap();
    assert!(
        CatalogV1::decode(&raw).is_ok(),
        "tombstone plus replacement archive is not duplicate active identity"
    );
}

use desktop_core::plugins::host::{
    marketplace::{
        marketplace_signing_bytes, InstallationAcceptanceV1, MarketplaceClient, OfficialSourceV1,
        MARKET_PATH, OFFICIAL_REPOSITORY, SNAPSHOT_PATH,
    },
    trust::{canonical_bytes, sha256, PublisherScope},
    types::{PluginError, SignedMarketplaceV1, StableViewFileV1, StableViewInventoryV1},
};
use std::collections::{BTreeMap, BTreeSet};
const COMMIT: &str = "1111111111111111111111111111111111111111";

#[tokio::test]
#[ignore = "requires explicitly published Stable marketplace and its exact main commit"]
async fn published_stable_market_refreshes_from_one_commit_and_reopens_offline() {
    let expected =
        std::env::var("STABLE_MARKET_COMMIT").expect("reviewed public marketplace commit");
    let directory = tempfile::tempdir().unwrap();
    let mut client =
        MarketplaceClient::open(directory.path(), PublisherTrust::production()).unwrap();
    let snapshot = client.refresh(&OfficialSourceV1::approved()).await.unwrap();
    assert_eq!(snapshot.commit, expected);
    let packages: BTreeSet<_> = snapshot
        .releases()
        .map(|r| r.release.package_id.as_str())
        .collect();
    assert_eq!(packages, BTreeSet::from(["dlubal-rfem", "rhino"]));
    for receipt in snapshot.releases() {
        let root: serde_json::Value = serde_json::from_slice(
            snapshot
                .plugin_root_bytes(&receipt.release.package_id)
                .unwrap(),
        )
        .unwrap();
        assert_eq!(root["name"], receipt.release.package_id);
        assert_eq!(root["version"], receipt.release.plugin_version.to_string());
    }
    // Reopening the existing verifier reads the verified cache without a network request.
    drop(client);
    let reopened = MarketplaceClient::open(directory.path(), PublisherTrust::production()).unwrap();
    assert_eq!(reopened.cached().unwrap().digest, snapshot.digest);
    assert_eq!(reopened.cached().unwrap().commit, expected);
}

#[tokio::test]
#[ignore = "requires the published official dlubal-rhino skill market"]
async fn published_dlubal_rhino_is_available_through_package_manager() {
    use desktop_core::plugins::manager::PluginManager;
    let expected = std::env::var("STABLE_MARKET_COMMIT").unwrap();
    let directory = tempfile::tempdir().unwrap();
    let mut market =
        MarketplaceClient::open(directory.path(), PublisherTrust::production()).unwrap();
    let snapshot = market.refresh(&OfficialSourceV1::approved()).await.unwrap();
    assert_eq!(snapshot.commit, expected);
    let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
    let available = manager.list_available_skill_packages().unwrap();
    let skill = available
        .iter()
        .find(|item| item.package_id == "dlubal-rhino")
        .unwrap();
    assert!(skill.installable);
    assert_eq!(skill.skills.len(), 1);
    assert_eq!(skill.skills[0].skill_id, "rhino-to-rfem-structural-model");
    assert!(manager
        .preview_available_skill(&skill.package_id, &skill.digest, &skill.skills[0].skill_id)
        .unwrap()
        .contains("RFEM"));
    let installed = manager
        .install_official_skill_package(&skill.package_id)
        .await
        .unwrap();
    let installed = settled_skill_package(&manager, installed).await;
    assert_eq!(installed.package_id, "dlubal-rhino");
    assert_eq!(
        installed.skills[0].skill_id,
        "rhino-to-rfem-structural-model"
    );
}

#[test]
#[ignore = "requires the exact remotely signed T35 first-market review artifact"]
fn real_first_market_candidate_verifies_with_current_host_roots() {
    fn collect(
        root: &std::path::Path,
        directory: &std::path::Path,
        files: &mut BTreeMap<String, Vec<u8>>,
    ) {
        for entry in std::fs::read_dir(directory).unwrap() {
            let entry = entry.unwrap();
            let path = entry.path();
            assert!(!entry.file_type().unwrap().is_symlink());
            if path.is_dir() {
                collect(root, &path, files);
            } else if path.file_name().unwrap() != "review.json" {
                files.insert(
                    path.strip_prefix(root)
                        .unwrap()
                        .to_str()
                        .unwrap()
                        .replace('\\', "/"),
                    std::fs::read(&path).unwrap(),
                );
            }
        }
    }
    let root = std::path::PathBuf::from(std::env::var("CANDIDATE_MARKET_ROOT").unwrap());
    let report: serde_json::Value =
        serde_json::from_slice(&std::fs::read(root.join("review.json")).unwrap()).unwrap();
    assert_eq!(report["stablePublication"], false);
    assert_eq!(report["finalApprovalRequired"], true);
    let mut files = BTreeMap::new();
    collect(&root, &root, &mut files);
    assert_eq!(sha256(&files[MARKET_PATH]), report["marketplaceSha256"]);
    assert_eq!(sha256(&files[SNAPSHOT_PATH]), report["snapshotSha256"]);
    let directory = tempfile::tempdir().unwrap();
    let mut client =
        MarketplaceClient::open(directory.path(), PublisherTrust::production()).unwrap();
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_secs();
    let snapshot = client
        .refresh_tree(
            &OfficialSourceV1::approved(),
            report["sourceCommit"].as_str().unwrap(),
            files.clone(),
            now,
        )
        .unwrap();
    let mut packages: Vec<_> = snapshot
        .releases()
        .map(|r| r.release.package_id.as_str())
        .collect();
    packages.sort_unstable();
    assert_eq!(packages, ["dlubal-rfem", "rhino"]);
    for package in packages {
        assert_eq!(
            snapshot.plugin_root_bytes(package).unwrap(),
            files[&format!("published/{package}/plugin.json")]
        );
    }
    assert_eq!(client.cached().unwrap().digest, snapshot.digest);
}

fn trust() -> PublisherTrust {
    PublisherTrust::with_scopes(
        [(
            "internal-fixture-only".into(),
            SigningKey::from_bytes(&[9; 32]).verifying_key().to_bytes(),
        )],
        [(
            "internal-fixture-only".into(),
            PublisherScope {
                repository_identity: OFFICIAL_REPOSITORY.into(),
                release_packages: BTreeSet::from(["fixture-engineering".into()]),
                marketplace_packages: BTreeSet::from(["fixture-engineering".into()]),
            },
        )],
    )
}
fn resign_release(r: &mut SignedReleaseV1) {
    r.signature = SigningKey::from_bytes(&[9; 32])
        .sign(&r.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect();
}
fn fixture() -> (SignedMarketplaceV1, BTreeMap<String, Vec<u8>>) {
    let root = std::fs::read(fixtures::unified::fixture_source_root().join("plugin.json")).unwrap();
    let identity: serde_json::Value = serde_json::from_slice(&root).unwrap();
    let mut release = fixtures::release();
    for field in [
        "platform",
        "hostContract",
        "agentContract",
        "startupEnvelopeVersion",
        "entrypoint",
        "module",
        "components",
        "mcp",
        "software",
        "adapter",
        "configurationSchemaVersion",
    ] {
        release[field] = identity["extensions"]["io.github.xiaoyugan666.native"][field].clone();
    }
    release["packageId"] = identity["name"].clone();
    release["artifactVariantId"] = serde_json::json!("windows-x86_64-fixture-engineering-1");
    let preview = br#"{"normalizationVersion":1,"tools":[]}"#.to_vec();
    release["toolCatalogDigest"] = serde_json::json!(sha256(&preview));
    let mut r = fixtures::unified::fixture_signed_release();
    r.release = serde_json::from_value(release).unwrap();
    r.archive.url="https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-fixture-engineering-v0.1.0/fixture-engineering.zip".into();
    r.not_before = 100;
    r.expires_at = 200;
    resign_release(&mut r);
    let portable = BTreeMap::from([
        ("plugin.json".to_string(), root),
        ("README.md".into(), b"fixture".to_vec()),
        ("configuration.schema.json".into(), b"{}".to_vec()),
        ("tool-preview.json".into(), preview),
        ("skills/fixture/SKILL.md".into(), b"fixture".to_vec()),
    ]);
    let view = StableViewInventoryV1 {
        package_id: "fixture-engineering".into(),
        source_path: "./published/fixture-engineering".into(),
        files: portable
            .iter()
            .map(|(path, bytes)| StableViewFileV1 {
                path: path.clone(),
                byte_length: bytes.len() as u64,
                sha256: sha256(bytes),
            })
            .collect(),
    };
    let raw=canonical_bytes(&serde_json::json!({"name":"team-stable","interface":{"displayName":"Official stable plugins"},"plugins":[{"name":"fixture-engineering","source":{"source":"local","path":"./published/fixture-engineering"},"policy":{"installation":"AVAILABLE","authentication":"ON_USE"},"category":"Engineering Design"}]})).unwrap();
    let mut env = SignedMarketplaceV1 {
        skill_releases: vec![],
        marketplace_schema_version: 1,
        repository_identity: OFFICIAL_REPOSITORY.into(),
        sequence: 1,
        marketplace_sha256: sha256(&raw),
        releases: vec![r],
        views: vec![view],
        publisher_key_id: "internal-fixture-only".into(),
        not_before: 100,
        expires_at: 200,
        signature: String::new(),
    };
    let mut files = portable
        .into_iter()
        .map(|(path, bytes)| (format!("published/fixture-engineering/{path}"), bytes))
        .collect::<BTreeMap<_, _>>();
    files.insert(MARKET_PATH.into(), raw);
    seal(&mut env, &mut files);
    (env, files)
}
fn seal(env: &mut SignedMarketplaceV1, files: &mut BTreeMap<String, Vec<u8>>) {
    env.signature = SigningKey::from_bytes(&[9; 32])
        .sign(&marketplace_signing_bytes(env).unwrap())
        .to_bytes()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect();
    files.insert(SNAPSHOT_PATH.into(), canonical_bytes(env).unwrap());
}

#[test]
fn signed_connector_market_view_may_have_no_skills() {
    let (mut envelope, mut files) = fixture();
    envelope.views[0]
        .files
        .retain(|file| !file.path.starts_with("skills/"));
    files.remove("published/fixture-engineering/skills/fixture/SKILL.md");
    seal(&mut envelope, &mut files);
    let directory = tempfile::tempdir().unwrap();
    let mut client = MarketplaceClient::open(directory.path(), trust()).unwrap();
    assert!(client
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_ok());
}

fn skill_only_fixture() -> (SignedMarketplaceV1, BTreeMap<String, Vec<u8>>) {
    use desktop_core::plugins::host::catalog::{ArchiveV1, SignedSkillReleaseV1, SkillReleaseV1};
    let (mut envelope, mut files) = fixture();
    let root_key = "published/fixture-engineering/plugin.json";
    let mut root: serde_json::Value = serde_json::from_slice(&files[root_key]).unwrap();
    root.as_object_mut().unwrap().remove("extensions");
    files.insert(root_key.into(), canonical_bytes(&root).unwrap());
    files.insert(
        "published/fixture-engineering/skills/fixture/SKILL.md".into(),
        b"---\nname: fixture\ndescription: Fixture\n---\n# Fixture\n".to_vec(),
    );
    envelope.releases.clear();
    envelope.views[0].files.retain(|file| {
        file.path == "plugin.json" || file.path == "README.md" || file.path.starts_with("skills/")
    });
    for file in &mut envelope.views[0].files {
        let bytes = &files[&format!("published/fixture-engineering/{}", file.path)];
        file.sha256 = sha256(bytes);
        file.byte_length = bytes.len() as u64;
    }
    files.retain(|key, _| {
        !key.starts_with("published/")
            || envelope.views[0]
                .files
                .iter()
                .any(|file| key == &format!("published/fixture-engineering/{}", file.path))
    });
    let mut receipt = SignedSkillReleaseV1 {
        release: SkillReleaseV1 { package_id: "fixture-engineering".into(), plugin_version: "0.1.0".parse().unwrap(), release_sequence: 1, files_digest: sha256(&canonical_bytes(&envelope.views[0].files).unwrap()) },
        archive: ArchiveV1 { url: "https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-fixture-engineering-v0.1.0/fixture-engineering.zip".into(), byte_length: 42, sha256: format!("sha256:{}", "b".repeat(64)) },
        publisher_key_id: "internal-fixture-only".into(), not_before: 100, expires_at: 200, revoked: false, signature: String::new(),
    };
    receipt.signature = SigningKey::from_bytes(&[9; 32])
        .sign(&receipt.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    envelope.skill_releases = vec![receipt];
    seal(&mut envelope, &mut files);
    (envelope, files)
}

#[test]
fn signed_skill_only_market_view_has_no_native_provider() {
    let (_, files) = skill_only_fixture();
    let directory = tempfile::tempdir().unwrap();
    let mut client = MarketplaceClient::open(directory.path(), trust()).unwrap();
    let snapshot = client
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .unwrap();
    assert_eq!(snapshot.skill_releases().count(), 1);
    assert!(snapshot.releases().next().is_none());
    let verified = client
        .authorize_skill_install("fixture-engineering", 150)
        .unwrap();
    assert_eq!(verified.package_id(), "fixture-engineering");
    assert_eq!(
        verified.file_bytes("skills/fixture/SKILL.md").unwrap(),
        b"---\nname: fixture\ndescription: Fixture\n---\n# Fixture\n"
    );
    assert!(client
        .authorize_skill_install("fixture-engineering", 201)
        .is_err());
}

#[test]
fn skill_only_market_rejects_tampering_and_release_rollback() {
    let (mut envelope, mut files) = skill_only_fixture();
    let key = SigningKey::from_bytes(&[9; 32]);
    envelope.skill_releases[0].release.release_sequence = 2;
    envelope.skill_releases[0].signature = key
        .sign(&envelope.skill_releases[0].signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    seal(&mut envelope, &mut files);
    let directory = tempfile::tempdir().unwrap();
    let mut client = MarketplaceClient::open(directory.path(), trust()).unwrap();
    client
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    let mut tampered = files.clone();
    tampered.insert(
        "published/fixture-engineering/skills/fixture/SKILL.md".into(),
        b"changed".to_vec(),
    );
    assert!(client
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, tampered, 150)
        .is_err());
    let mut rollback = envelope.clone();
    rollback.sequence += 1;
    rollback.skill_releases[0].release.release_sequence = 1;
    rollback.skill_releases[0].signature = key
        .sign(&rollback.skill_releases[0].signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    let mut rollback_files = files;
    seal(&mut rollback, &mut rollback_files);
    assert!(client
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, rollback_files, 150)
        .is_err());
}

#[tokio::test]
async fn signed_skill_package_installs_without_creating_a_connector() {
    use desktop_core::plugins::manager::PluginManager;
    let (mut envelope, mut files) = skill_only_fixture();
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_secs();
    envelope.not_before = now - 10;
    envelope.expires_at = now + 3600;
    envelope.skill_releases[0].not_before = now - 10;
    envelope.skill_releases[0].expires_at = now + 3600;
    let key = SigningKey::from_bytes(&[9; 32]);
    envelope.skill_releases[0].signature = key
        .sign(&envelope.skill_releases[0].signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    seal(&mut envelope, &mut files);
    let directory = tempfile::tempdir().unwrap();
    let mut market = MarketplaceClient::open(directory.path(), trust()).unwrap();
    market
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, now)
        .unwrap();
    let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
    let available = manager.list_available_skill_packages().unwrap();
    assert_eq!(available.len(), 1);
    assert_eq!(available[0].package_id, "fixture-engineering");
    assert!(!available[0].installed);
    assert!(manager
        .preview_available_skill("fixture-engineering", &available[0].digest, "fixture")
        .unwrap()
        .contains("name: fixture"));
    assert!(manager
        .preview_available_skill("fixture-engineering", "sha256:bad", "fixture")
        .is_err());
    let result = manager
        .install_official_skill_package("fixture-engineering")
        .await
        .unwrap();
    assert_eq!(
        result.state,
        desktop_core::plugins::operation::PluginOperationStateV2::Queued
    );
    assert!(manager
        .list_official_skill_operations()
        .unwrap()
        .iter()
        .any(|op| op.operation_id == result.operation_id));
    let result = settled_skill_package(&manager, result).await;
    assert_eq!(result.package_id, "fixture-engineering");
    assert_eq!(result.skills[0].skill_id, "fixture");
    assert!(manager.list_available_skill_packages().unwrap()[0].installed);
    assert!(manager.list().unwrap().is_empty());
}

#[tokio::test]
async fn installed_skill_release_cannot_be_downgraded_with_a_fresh_market_cache() {
    use desktop_core::plugins::manager::PluginManager;
    let (mut envelope, mut files) = skill_only_fixture();
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_secs();
    envelope.not_before = now - 10;
    envelope.expires_at = now + 3600;
    envelope.skill_releases[0].not_before = now - 10;
    envelope.skill_releases[0].expires_at = now + 3600;
    let key = SigningKey::from_bytes(&[9; 32]);
    envelope.skill_releases[0].release.release_sequence = 2;
    envelope.skill_releases[0].signature = key
        .sign(&envelope.skill_releases[0].signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    seal(&mut envelope, &mut files);
    let directory = tempfile::tempdir().unwrap();
    let mut market = MarketplaceClient::open(directory.path(), trust()).unwrap();
    market
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), now)
        .unwrap();
    let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
    let installed = manager
        .install_official_skill_package("fixture-engineering")
        .await
        .unwrap();
    let installed = settled_skill_package(&manager, installed).await;
    drop(manager);
    envelope.skill_releases[0].release.release_sequence = 1;
    envelope.skill_releases[0].signature = key
        .sign(&envelope.skill_releases[0].signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    seal(&mut envelope, &mut files);
    let alternate = tempfile::tempdir().unwrap();
    let mut fresh_market = MarketplaceClient::open(alternate.path(), trust()).unwrap();
    fresh_market
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, now)
        .unwrap();
    let manager = PluginManager::open_with_market(directory.path(), fresh_market).unwrap();
    assert_eq!(
        manager
            .install_official_skill_package_revision(
                "fixture-engineering",
                Some(installed.revision)
            )
            .await
            .unwrap_err(),
        PluginError::DowngradeRejected
    );
}

#[tokio::test]
async fn revoked_skill_does_not_hide_other_packages_and_remains_removable() {
    use desktop_core::plugins::manager::PluginManager;
    let (mut envelope, mut files) = skill_only_fixture();
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_secs();
    envelope.not_before = now - 10;
    envelope.expires_at = now + 3600;
    envelope.skill_releases[0].not_before = now - 10;
    envelope.skill_releases[0].expires_at = now + 3600;
    let key = SigningKey::from_bytes(&[9; 32]);
    envelope.skill_releases[0].signature = key
        .sign(&envelope.skill_releases[0].signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    seal(&mut envelope, &mut files);
    let directory = tempfile::tempdir().unwrap();
    let mut market = MarketplaceClient::open(directory.path(), trust()).unwrap();
    market
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), now)
        .unwrap();
    let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
    let installed = manager
        .install_official_skill_package("fixture-engineering")
        .await
        .unwrap();
    let installed = settled_skill_package(&manager, installed).await;
    let source = directory.path().join("local-source");
    std::fs::create_dir_all(&source).unwrap();
    std::fs::write(
        source.join("SKILL.md"),
        b"---\nname: local-skill\ndescription: Local\n---\n# Local\n",
    )
    .unwrap();
    let candidate = manager.capture_local_package(&source, None).unwrap();
    manager
        .confirm_local_package(&candidate.token, &candidate.digest, None)
        .await
        .unwrap();
    drop(manager);
    envelope.sequence += 1;
    envelope.skill_releases[0].revoked = true;
    envelope.skill_releases[0].signature = key
        .sign(&envelope.skill_releases[0].signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    seal(&mut envelope, &mut files);
    let mut market = MarketplaceClient::open(directory.path(), trust()).unwrap();
    let _ = market.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, now);
    let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
    let items = manager.list_local_packages().unwrap();
    assert_eq!(items.len(), 2);
    assert!(
        items
            .iter()
            .find(|item| item.package_id == "fixture-engineering")
            .unwrap()
            .revoked
    );
    assert!(
        !items
            .iter()
            .find(|item| item.source == "local")
            .unwrap()
            .revoked
    );
    assert!(manager
        .set_local_package_enabled("fixture-engineering", installed.revision, true)
        .await
        .is_err());
    assert!(
        !manager
            .uninstall_local_package("fixture-engineering", installed.revision)
            .await
            .unwrap()
            .removed
    );
}

#[test]
fn signed_connector_market_rejects_orphaned_skill_resource() {
    let (mut envelope, mut files) = fixture();
    envelope.views[0]
        .files
        .retain(|file| !file.path.starts_with("skills/"));
    files.remove("published/fixture-engineering/skills/fixture/SKILL.md");
    let path = "skills/fixture/reference.md";
    let bytes = b"orphan".to_vec();
    envelope.views[0].files.push(StableViewFileV1 {
        path: path.into(),
        byte_length: bytes.len() as u64,
        sha256: sha256(&bytes),
    });
    files.insert(format!("published/fixture-engineering/{path}"), bytes);
    seal(&mut envelope, &mut files);
    let directory = tempfile::tempdir().unwrap();
    let mut client = MarketplaceClient::open(directory.path(), trust()).unwrap();
    assert!(client
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_err());
}
fn client(dir: &tempfile::TempDir) -> MarketplaceClient {
    MarketplaceClient::open(dir.path(), trust()).unwrap()
}

#[test]
fn signed_root_markdown_is_portable_but_runtime_paths_and_binary_files_are_not() {
    for (path, allowed) in [
        ("ORIGIN.md", true),
        ("provider/ORIGIN.md", false),
        ("ORIGIN.md.dll", false),
    ] {
        let (mut envelope, mut files) = fixture();
        let bytes = b"Signed provenance document.".to_vec();
        files.insert(
            format!("published/fixture-engineering/{path}"),
            bytes.clone(),
        );
        envelope.views[0].files.push(StableViewFileV1 {
            path: path.into(),
            byte_length: bytes.len() as u64,
            sha256: sha256(&bytes),
        });
        seal(&mut envelope, &mut files);
        let directory = tempfile::tempdir().unwrap();
        let mut client = client(&directory);
        let result = client.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150);
        if allowed {
            let snapshot = result.unwrap();
            assert_eq!(
                snapshot.portable_file_bytes("fixture-engineering", path),
                Some(bytes.as_slice())
            );
            files.insert(
                format!("published/fixture-engineering/{path}"),
                b"tampered".to_vec(),
            );
            assert!(client
                .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
                .is_err());
        } else {
            assert_eq!(result.err(), Some(PluginError::UnsafeArchive));
        }
    }
}

#[test]
fn test_bad_market_keeps_verified_cache() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (_, files) = fixture();
    let first = c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    let mut bad = files;
    bad.insert(MARKET_PATH.into(), b"{}".to_vec());
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, bad, 150)
        .is_err());
    assert_eq!(c.cached().unwrap().digest, first.digest);
    assert_eq!(client(&dir).cached().unwrap().digest, first.digest);
    assert_eq!(
        first.portable_file_bytes("fixture-engineering", "configuration.schema.json"),
        Some(b"{}".as_slice())
    );
    for (package, path) in [
        ("fixture-engineering", "../plugin.json"),
        ("fixture-engineering", "/plugin.json"),
        ("other-plugin", "plugin.json"),
        ("fixture-engineering", "published/other/plugin.json"),
        ("fixture-engineering", "not-in-inventory.txt"),
    ] {
        assert!(first.portable_file_bytes(package, path).is_none());
    }
    let reopened = client(&dir);
    assert_eq!(
        reopened
            .cached()
            .unwrap()
            .portable_file_bytes("fixture-engineering", "configuration.schema.json"),
        Some(b"{}".as_slice())
    );
}
#[test]
fn first_bad_refresh_is_error_and_no_fake_empty_cache() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, BTreeMap::new(), 150)
        .is_err());
    assert!(c.cached().is_none());
}
#[test]
fn test_known_revocation_survives_bad_refresh() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (mut env, mut files) = fixture();
    let receipt = env.releases[0].clone();
    let accepted = InstallationAcceptanceV1::accept(
        &trust().verify(&receipt, 150, None).unwrap(),
        150,
        "synthetic-1",
    )
    .unwrap();
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    let package_accepted = InstallationAcceptanceV1::accept_package(
        &c.authorize_install(&receipt, 150).unwrap(),
        150,
        c.cached()
            .unwrap()
            .plugin_root_bytes("fixture-engineering")
            .unwrap(),
    )
    .unwrap();
    env.sequence = 2;
    env.releases[0].revoked = true;
    resign_release(&mut env.releases[0]);
    seal(&mut env, &mut files);
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_err());
    assert_eq!(
        c.trust().verify_installed(&receipt, &accepted).err(),
        Some(PluginError::ReleaseRevoked)
    );
    let reopened = client(&dir);
    assert_eq!(
        reopened
            .trust()
            .verify_installed(&receipt, &package_accepted)
            .err(),
        Some(PluginError::ReleaseRevoked)
    );
    assert_eq!(
        reopened.trust().verify_installed(&receipt, &accepted).err(),
        Some(PluginError::ReleaseRevoked)
    );
    assert!(reopened.cached().is_some());
}
#[test]
fn test_expired_install_authorization_does_not_expire_accepted_package() {
    let (env, _) = fixture();
    let r = &env.releases[0];
    let t = trust();
    let verified = t.verify(r, 150, None).unwrap();
    let accepted = InstallationAcceptanceV1::accept(&verified, 150, "synthetic-1").unwrap();
    assert_eq!(
        t.verify(r, 250, None).err(),
        Some(PluginError::ReleaseExpired)
    );
    assert!(t.verify_installed(r, &accepted).is_ok());
    assert!(InstallationAcceptanceV1::accept(&verified, 250, "synthetic-1").is_err());
    assert!(InstallationAcceptanceV1::accept(&verified, 150, "unsupported").is_err());
    let mut changed = r.clone();
    changed.release.files_digest = sha256(b"changed");
    resign_release(&mut changed);
    assert_eq!(
        t.verify_installed(&changed, &accepted).err(),
        Some(PluginError::ArtifactMismatch)
    );
}

#[test]
fn package_acceptance_without_software_survives_expiry_and_keeps_runtime_compatibility_checks() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (env, files) = fixture();
    let snapshot = c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .unwrap();
    let receipt = &env.releases[0];
    let verified = c.authorize_install(receipt, 150).unwrap();
    let accepted = InstallationAcceptanceV1::accept_package(
        &verified,
        150,
        snapshot.plugin_root_bytes("fixture-engineering").unwrap(),
    )
    .unwrap();
    assert_eq!(
        serde_json::to_value(&accepted).unwrap()["softwareBuild"],
        serde_json::Value::Null
    );
    assert!(c.trust().verify_installed(receipt, &accepted).is_ok());
    assert!(matches!(
        c.authorize_install(receipt, 250),
        Err(PluginError::ReleaseExpired)
    ));
    assert!(c.trust().verify_installed(receipt, &accepted).is_ok());
    assert!(accepted
        .verify_compatibility(receipt, 1, 1, 3, "synthetic-1")
        .is_ok());
    assert!(accepted
        .verify_compatibility(receipt, 1, 1, 3, "unsupported")
        .is_err());
    assert!(accepted
        .verify_compatibility(receipt, 2, 1, 3, "synthetic-1")
        .is_err());
    assert!(InstallationAcceptanceV1::accept_package(
        &verified,
        250,
        snapshot.plugin_root_bytes("fixture-engineering").unwrap()
    )
    .is_err());
}
#[test]
fn test_expired_market_cannot_authorize_new_install() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (mut env, mut files) = fixture();
    env.expires_at = 160;
    seal(&mut env, &mut files);
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .unwrap();
    assert!(c.authorize_install(&env.releases[0], 155).is_ok());
    assert_eq!(
        c.authorize_install(&env.releases[0], 170).err(),
        Some(PluginError::ReleaseExpired)
    );
    assert_eq!(
        c.authorize_install(&env.releases[0], 201).err(),
        Some(PluginError::ReleaseExpired)
    );
}
#[test]
fn test_development_main_version_never_replaces_stable() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (env, mut files) = fixture();
    files.insert(
        "plugins/fixture-engineering/plugin.json".into(),
        br#"{"version":"99.0.0"}"#.to_vec(),
    );
    let verified = c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .unwrap();
    assert_eq!(verified.releases().next().unwrap(), &env.releases[0]);
}
#[test]
fn test_mixed_market_tree_or_view_receipt_mismatch_rejected() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (_, mut files) = fixture();
    files.insert(
        "published/fixture-engineering/plugin.json".into(),
        b"changed".to_vec(),
    );
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_err());
    let (mut env, mut files) = fixture();
    env.releases[0].release.plugin_version = "0.2.0".parse().unwrap();
    resign_release(&mut env.releases[0]);
    seal(&mut env, &mut files);
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_err());
}
#[test]
fn unsigned_revocation_does_not_poison_local_trust() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (mut env, mut files) = fixture();
    let r = env.releases[0].clone();
    let accepted = InstallationAcceptanceV1::accept(
        &trust().verify(&r, 150, None).unwrap(),
        150,
        "synthetic-1",
    )
    .unwrap();
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    env.sequence = 2;
    env.releases[0].revoked = true;
    seal(&mut env, &mut files);
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_err());
    assert!(c.trust().verify_installed(&r, &accepted).is_ok());
}
#[test]
fn downgrade_and_same_sequence_changed_tree_are_rejected() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (mut env, mut files) = fixture();
    env.sequence = 2;
    seal(&mut env, &mut files);
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    env.sequence = 1;
    seal(&mut env, &mut files);
    assert_eq!(
        c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
            .err(),
        Some(PluginError::DowngradeRejected)
    );
    env.sequence = 2;
    env.expires_at = 190;
    seal(&mut env, &mut files);
    assert_eq!(
        c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
            .err(),
        Some(PluginError::ArtifactMismatch)
    );
}
#[test]
fn scope_wrong_repository_path_escape_case_collision_and_extra_file_rejected() {
    for kind in 0..6 {
        let dir = tempfile::tempdir().unwrap();
        let mut c = client(&dir);
        let (mut env, mut files) = fixture();
        match kind {
            0 => env.repository_identity = "github:attacker/repo".into(),
            1 => env.publisher_key_id = "unknown".into(),
            2 => env.views[0].files[0].path = "../escape".into(),
            3 => env.views[0].files.push(StableViewFileV1 {
                path: "PLUGIN.json".into(),
                byte_length: 1,
                sha256: sha256(b"x"),
            }),
            4 => {
                files.insert(
                    "published/fixture-engineering/unlisted.md".into(),
                    b"x".to_vec(),
                );
            }
            _ => env.views[0].files[0].path = "CON.txt".into(),
        };
        seal(&mut env, &mut files);
        assert!(c
            .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
            .is_err());
    }
}

#[test]
fn signed_view_cannot_publish_executable_or_undeclared_portable_root() {
    for path in ["provider.exe", "startup-envelope.schema.json"] {
        let dir = tempfile::tempdir().unwrap();
        let mut c = client(&dir);
        let (mut env, mut files) = fixture();
        env.views[0].files.push(StableViewFileV1 {
            path: path.into(),
            byte_length: 1,
            sha256: sha256(b"x"),
        });
        files.insert(
            format!("published/fixture-engineering/{path}"),
            b"x".to_vec(),
        );
        seal(&mut env, &mut files);
        assert!(
            c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
                .is_err(),
            "portable view must exclude {path}"
        );
    }
}
#[test]
fn market_signature_payload_matches_python_v1_canonical_contract() {
    let env = SignedMarketplaceV1 {
        skill_releases: vec![],
        marketplace_schema_version: 1,
        repository_identity: OFFICIAL_REPOSITORY.into(),
        sequence: 3,
        marketplace_sha256: format!("sha256:{}", "a".repeat(64)),
        releases: vec![],
        views: vec![],
        publisher_key_id: "publisher-v1".into(),
        not_before: 100,
        expires_at: 200,
        signature: "excluded".into(),
    };
    // Literal from P sign_envelope/sign_marketplace's public V1 contract, independently of
    // the Rust fixture signer. All keys except signature plus signatureSchemaVersion=1.
    let expected = format!(
        r#"{{"expiresAt":200,"marketplaceSchemaVersion":1,"marketplaceSha256":"sha256:{}","notBefore":100,"publisherKeyId":"publisher-v1","releases":[],"repositoryIdentity":"github:XIAOYUGAN666/opendesign-plugins","sequence":3,"signatureSchemaVersion":1,"views":[]}}"#,
        "a".repeat(64)
    );
    assert_eq!(
        marketplace_signing_bytes(&env).unwrap(),
        expected.as_bytes()
    );
}
#[test]
fn fixture_root_key_never_becomes_production_or_wrong_purpose_trust() {
    let (env, files) = fixture();
    let dir = tempfile::tempdir().unwrap();
    let mut c = MarketplaceClient::open(dir.path(), PublisherTrust::production()).unwrap();
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .is_err());
    let dir = tempfile::tempdir().unwrap();
    let t = PublisherTrust::new([(
        "internal-fixture-only".into(),
        SigningKey::from_bytes(&[9; 32]).verifying_key().to_bytes(),
    )]);
    assert!(t.verify(&env.releases[0], 150, None).is_ok());
    let mut c = MarketplaceClient::open(dir.path(), t).unwrap();
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_err());
}
#[test]
fn authenticated_tombstone_and_replacement_are_cached_active_only() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (mut env, mut files) = fixture();
    let mut old = env.releases[0].clone();
    old.revoked = true;
    old.archive.sha256 = sha256(b"revoked-old");
    resign_release(&mut old);
    env.releases.insert(0, old.clone());
    seal(&mut env, &mut files);
    let snapshot = c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .unwrap();
    assert_eq!(snapshot.releases().count(), 1);
    assert!(c.authorize_install(&env.releases[1], 150).is_ok());
    assert!(c.authorize_install(&old, 150).is_err());
}
#[test]
fn expired_verified_cache_is_stale_and_accepted_receipt_still_verifies() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (env, files) = fixture();
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .unwrap();
    let c = client(&dir);
    assert!(c.cached().unwrap().is_stale(201));
    assert_eq!(
        c.authorize_install(&env.releases[0], 201).err(),
        Some(PluginError::ReleaseExpired)
    );
}

#[test]
fn higher_market_sequence_cannot_downgrade_release_or_forget_authentic_revocation() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (mut env, mut files) = fixture();
    env.releases[0].release.release_sequence = 2;
    resign_release(&mut env.releases[0]);
    seal(&mut env, &mut files);
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    let old = env.releases[0].clone();
    let accepted = InstallationAcceptanceV1::accept(
        &trust().verify(&old, 150, None).unwrap(),
        150,
        "synthetic-1",
    )
    .unwrap();
    let mut tombstone = old.clone();
    tombstone.revoked = true;
    resign_release(&mut tombstone);
    env.sequence = 2;
    env.releases[0].release.release_sequence = 1;
    env.releases[0].archive.sha256 = sha256(b"downgrade");
    resign_release(&mut env.releases[0]);
    env.releases.push(tombstone);
    seal(&mut env, &mut files);
    assert_eq!(
        c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
            .err(),
        Some(PluginError::DowngradeRejected)
    );
    assert_eq!(
        c.trust().verify_installed(&old, &accepted).err(),
        Some(PluginError::ReleaseRevoked)
    );
    assert_eq!(
        client(&dir).trust().verify_installed(&old, &accepted).err(),
        Some(PluginError::ReleaseRevoked)
    );
}
#[test]
fn cache_and_revocation_state_reverify_even_with_recomputed_local_checksum() {
    for trust_state in [false, true] {
        let dir = tempfile::tempdir().unwrap();
        let mut c = client(&dir);
        let (env, files) = fixture();
        c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
            .unwrap();
        let path = dir.path().join(if trust_state {
            "market-trust.jsonl"
        } else {
            "market-cache.jsonl"
        });
        let raw = std::fs::read(&path).unwrap();
        let mut line: serde_json::Value = serde_json::from_slice(&raw).unwrap();
        if trust_state {
            line["payload"]["revokedArchives"] =
                serde_json::json!({"fixture-engineering": [sha256(b"forged")]});
        } else {
            line["payload"]["files"]["published/fixture-engineering/plugin.json"] =
                serde_json::json!([1, 2, 3]);
        }
        line["payloadSha256"] =
            serde_json::json!(sha256(&canonical_bytes(&line["payload"]).unwrap()));
        let mut bytes = canonical_bytes(&line).unwrap();
        bytes.push(b'\n');
        std::fs::write(path, bytes).unwrap();
        if trust_state {
            assert_eq!(
                MarketplaceClient::open(dir.path(), trust()).err(),
                Some(PluginError::Tampered)
            );
        } else {
            let loaded = MarketplaceClient::open(dir.path(), trust()).unwrap();
            assert!(loaded.cached().is_none());
            assert_eq!(loaded.cache_error(), Some(PluginError::ArtifactMismatch));
            assert_eq!(
                loaded.authorize_install(&env.releases[0], 150).err(),
                Some(PluginError::CatalogUnavailable)
            );
            let accepted = InstallationAcceptanceV1::accept(
                &trust().verify(&env.releases[0], 150, None).unwrap(),
                150,
                "synthetic-1",
            )
            .unwrap();
            assert!(loaded
                .trust()
                .verify_installed(&env.releases[0], &accepted)
                .is_ok());
        }
    }
}

#[test]
fn identical_refresh_does_not_consume_append_only_cache_capacity() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (_, files) = fixture();
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    let cache = std::fs::metadata(dir.path().join("market-cache.jsonl"))
        .unwrap()
        .len();
    let trust = std::fs::metadata(dir.path().join("market-trust.jsonl"))
        .unwrap()
        .len();
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 151)
        .unwrap();
    assert_eq!(
        std::fs::metadata(dir.path().join("market-cache.jsonl"))
            .unwrap()
            .len(),
        cache
    );
    assert_eq!(
        std::fs::metadata(dir.path().join("market-trust.jsonl"))
            .unwrap()
            .len(),
        trust
    );
}

#[test]
fn trusted_root_bytes_survive_bad_refresh_and_cache_reload() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (_, files) = fixture();
    let expected = files["published/fixture-engineering/plugin.json"].clone();
    let verified = c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    assert_eq!(
        verified.plugin_root_bytes("fixture-engineering"),
        Some(expected.as_slice())
    );
    for denied in [
        "unknown",
        "../fixture-engineering",
        "fixture-engineering/plugin.json",
    ] {
        assert!(verified.plugin_root_bytes(denied).is_none());
    }
    let mut bad = files;
    bad.insert(MARKET_PATH.into(), b"{}".to_vec());
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, bad, 150)
        .is_err());
    assert_eq!(
        c.cached().unwrap().plugin_root_bytes("fixture-engineering"),
        Some(expected.as_slice())
    );
    assert_eq!(
        client(&dir)
            .cached()
            .unwrap()
            .plugin_root_bytes("fixture-engineering"),
        Some(expected.as_slice())
    );
}
#[test]
fn caller_clock_advances_stale_and_install_denial_without_refresh() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (env, files) = fixture();
    let verified = c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .unwrap();
    assert!(!verified.is_stale(150));
    assert!(verified.is_stale(201));
    assert_eq!(
        c.authorize_install(&env.releases[0], 201).err(),
        Some(PluginError::ReleaseExpired)
    );
}

#[test]
fn superseded_valid_cache_never_grants_install_before_or_after_reopen() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (mut env, mut files) = fixture();
    let receipt = env.releases[0].clone();
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    env.sequence = 2;
    seal(&mut env, &mut files);
    files.insert(MARKET_PATH.into(), b"{}".to_vec());
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_err());
    assert!(c.cached().unwrap().is_stale(150));
    assert!(c.authorize_install(&receipt, 150).is_err());
    let reopened = client(&dir);
    assert!(reopened.cached().unwrap().is_stale(150));
    assert!(reopened.authorize_install(&receipt, 150).is_err());
}
#[test]
fn expired_authentic_tombstone_survives_invalid_active_and_market_rollback() {
    for rollback in [false, true] {
        let dir = tempfile::tempdir().unwrap();
        let mut c = client(&dir);
        let (mut env, mut files) = fixture();
        let receipt = env.releases[0].clone();
        let accepted = InstallationAcceptanceV1::accept(
            &trust().verify(&receipt, 150, None).unwrap(),
            150,
            "synthetic-1",
        )
        .unwrap();
        env.sequence = 2;
        seal(&mut env, &mut files);
        c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
            .unwrap();
        let mut revoked = receipt.clone();
        revoked.revoked = true;
        resign_release(&mut revoked);
        env.sequence = if rollback { 1 } else { 3 };
        env.not_before = 100;
        env.expires_at = 300;
        env.releases[0].archive.sha256 = sha256(b"new-invalid-active");
        env.releases[0].signature = "00".repeat(64);
        env.releases.push(revoked);
        seal(&mut env, &mut files);
        assert!(c
            .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 250)
            .is_err());
        assert_eq!(
            c.trust().verify_installed(&receipt, &accepted).err(),
            Some(PluginError::ReleaseRevoked)
        );
        assert_eq!(
            client(&dir)
                .trust()
                .verify_installed(&receipt, &accepted)
                .err(),
            Some(PluginError::ReleaseRevoked)
        );
    }
}
#[test]
fn future_or_unsigned_tombstone_never_revokes_accepted_package() {
    for future in [false, true] {
        let dir = tempfile::tempdir().unwrap();
        let mut c = client(&dir);
        let (mut env, mut files) = fixture();
        let receipt = env.releases[0].clone();
        let accepted = InstallationAcceptanceV1::accept(
            &trust().verify(&receipt, 150, None).unwrap(),
            150,
            "synthetic-1",
        )
        .unwrap();
        c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
            .unwrap();
        env.sequence = 2;
        env.releases[0].revoked = true;
        if future {
            env.releases[0].not_before = 160;
            resign_release(&mut env.releases[0]);
        }
        seal(&mut env, &mut files);
        assert!(c
            .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
            .is_err());
        assert!(c.trust().verify_installed(&receipt, &accepted).is_ok());
        assert!(client(&dir)
            .trust()
            .verify_installed(&receipt, &accepted)
            .is_ok());
    }
}
#[test]
fn corrupt_market_cache_keeps_loaded_trust_and_offline_hard_revocation() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (mut env, mut files) = fixture();
    let receipt = env.releases[0].clone();
    let accepted = InstallationAcceptanceV1::accept(
        &trust().verify(&receipt, 150, None).unwrap(),
        150,
        "synthetic-1",
    )
    .unwrap();
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    env.sequence = 2;
    env.releases[0].revoked = true;
    resign_release(&mut env.releases[0]);
    seal(&mut env, &mut files);
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_err());
    std::fs::write(dir.path().join("market-cache.jsonl"), b"corrupt\n").unwrap();
    let loaded = MarketplaceClient::open(dir.path(), trust())
        .expect("independently valid trust owner remains accessible");
    assert!(loaded.cached().is_none());
    assert_eq!(loaded.cache_error(), Some(PluginError::Tampered));
    assert!(loaded.authorize_install(&receipt, 150).is_err());
    assert_eq!(
        loaded.trust().verify_installed(&receipt, &accepted).err(),
        Some(PluginError::ReleaseRevoked)
    );
}

#[test]
fn expired_market_tombstone_is_hard_revocation_but_future_market_is_not_authority() {
    for future_market in [false, true] {
        let dir = tempfile::tempdir().unwrap();
        let mut c = client(&dir);
        let (mut env, mut files) = fixture();
        let receipt = env.releases[0].clone();
        let accepted = InstallationAcceptanceV1::accept(
            &trust().verify(&receipt, 150, None).unwrap(),
            150,
            "synthetic-1",
        )
        .unwrap();
        c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
            .unwrap();
        env.sequence = 2;
        env.releases[0].revoked = true;
        resign_release(&mut env.releases[0]);
        if future_market {
            env.not_before = 260;
            env.expires_at = 300;
        }
        seal(&mut env, &mut files);
        assert!(c
            .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 250)
            .is_err());
        if future_market {
            assert!(c.trust().verify_installed(&receipt, &accepted).is_ok());
        } else {
            assert_eq!(
                c.trust().verify_installed(&receipt, &accepted).err(),
                Some(PluginError::ReleaseRevoked)
            );
        }
        assert!(c.authorize_install(&receipt, 250).is_err());
    }
}

#[test]
fn live_replacement_with_expired_tombstone_authorizes_only_the_active_archive() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (mut env, mut files) = fixture();
    let original = env.releases[0].clone();
    let accepted = InstallationAcceptanceV1::accept(
        &trust().verify(&original, 150, None).unwrap(),
        150,
        "synthetic-1",
    )
    .unwrap();
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    let mut revoked = original.clone();
    revoked.revoked = true;
    resign_release(&mut revoked);
    let mut active = original.clone();
    active.archive.sha256 = sha256(b"new-live-archive");
    active.expires_at = 300;
    resign_release(&mut active);
    env.sequence = 2;
    env.expires_at = 300;
    env.releases = vec![revoked, active.clone()];
    seal(&mut env, &mut files);
    let snapshot = c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 250)
        .unwrap();
    assert_eq!(snapshot.releases().count(), 1);
    assert!(c.authorize_install(&active, 250).is_ok());
    assert_eq!(
        c.trust().verify_installed(&original, &accepted).err(),
        Some(PluginError::ReleaseRevoked)
    );
    let loaded = client(&dir);
    assert!(loaded.authorize_install(&active, 250).is_ok());
    assert_eq!(
        loaded.trust().verify_installed(&original, &accepted).err(),
        Some(PluginError::ReleaseRevoked)
    );
}
#[test]
fn live_market_cannot_override_expired_active_receipt_authorization() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (mut env, mut files) = fixture();
    env.expires_at = 300;
    seal(&mut env, &mut files);
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .unwrap();
    assert!(!c.cached().unwrap().is_stale(250));
    assert_eq!(
        c.authorize_install(&env.releases[0], 250).err(),
        Some(PluginError::ReleaseExpired)
    );
}

#[test]
fn authenticated_supersession_blocks_new_grants_even_when_trust_append_fails() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = client(&dir);
    let (mut env, mut files) = fixture();
    let receipt = env.releases[0].clone();
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    std::fs::write(dir.path().join("market-trust.jsonl"), b"corrupt\n").unwrap();
    env.sequence = 2;
    seal(&mut env, &mut files);
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_err());
    assert!(c.cached().unwrap().is_stale(150));
    assert!(c.authorize_install(&receipt, 150).is_err());
    assert_eq!(
        MarketplaceClient::open(dir.path(), trust()).err(),
        Some(PluginError::Tampered)
    );
}

fn two_package_trust() -> PublisherTrust {
    PublisherTrust::with_scopes(
        [
            (
                "internal-fixture-only".into(),
                SigningKey::from_bytes(&[9; 32]).verifying_key().to_bytes(),
            ),
            (
                "other-fixture-only".into(),
                SigningKey::from_bytes(&[8; 32]).verifying_key().to_bytes(),
            ),
        ],
        [
            (
                "internal-fixture-only".into(),
                PublisherScope {
                    repository_identity: OFFICIAL_REPOSITORY.into(),
                    release_packages: BTreeSet::from(["fixture-engineering".into()]),
                    marketplace_packages: BTreeSet::from([
                        "fixture-engineering".into(),
                        "other-engineering".into(),
                    ]),
                },
            ),
            (
                "other-fixture-only".into(),
                PublisherScope {
                    repository_identity: OFFICIAL_REPOSITORY.into(),
                    release_packages: BTreeSet::from(["other-engineering".into()]),
                    marketplace_packages: BTreeSet::new(),
                },
            ),
        ],
    )
}
#[test]
fn authenticated_tombstone_cannot_expand_its_signer_to_another_package_digest() {
    let dir = tempfile::tempdir().unwrap();
    let mut c = MarketplaceClient::open(dir.path(), two_package_trust()).unwrap();
    let (mut env, mut files) = fixture();
    let mut other = env.releases[0].clone();
    other.release.package_id = "other-engineering".into();
    other.release.components[0].id = "other-engineering".into();
    other.publisher_key_id = "other-fixture-only".into();
    other.archive.sha256 = sha256(b"other-package-archive");
    other.archive.url="https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-other-engineering-v0.1.0/other.zip".into();
    other.signature = SigningKey::from_bytes(&[8; 32])
        .sign(&other.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect();
    let accepted = InstallationAcceptanceV1::accept(
        &two_package_trust().verify(&other, 150, None).unwrap(),
        150,
        "synthetic-1",
    )
    .unwrap();
    c.refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    // The first signer is authorized for its own package only. Claiming the public digest
    // of another package in its own signed tombstone grants no authority over that package.
    env.sequence = 2;
    env.releases[0].revoked = true;
    env.releases[0].archive.sha256 = other.archive.sha256.clone();
    resign_release(&mut env.releases[0]);
    seal(&mut env, &mut files);
    assert!(c
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_err());
    assert!(c.trust().verify_installed(&other, &accepted).is_ok());
    let loaded = MarketplaceClient::open(dir.path(), two_package_trust()).unwrap();
    assert!(loaded.trust().verify_installed(&other, &accepted).is_ok());
}

#[test]
fn shared_market_retains_authenticated_revocation_after_failed_tree() {
    use desktop_core::plugins::host::marketplace::SharedMarketplace;
    let dir = tempfile::tempdir().unwrap();
    let shared = std::sync::Arc::new(SharedMarketplace::new(client(&dir)));
    let pending_owner = shared.clone();
    let (mut envelope, mut files) = fixture();
    let receipt = envelope.releases[0].clone();
    shared
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files.clone(), 150)
        .unwrap();
    let root = shared
        .cached()
        .unwrap()
        .plugin_root_bytes("fixture-engineering")
        .unwrap()
        .to_vec();
    envelope.sequence = 2;
    envelope.releases[0].revoked = true;
    resign_release(&mut envelope.releases[0]);
    seal(&mut envelope, &mut files);
    files.insert(MARKET_PATH.into(), b"{}".to_vec());
    assert!(shared
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .is_err());
    assert!(pending_owner.cached().unwrap().is_stale(150));
    let published = std::sync::atomic::AtomicBool::new(false);
    assert!(pending_owner
        .with_install_authority(
            &receipt,
            &root,
            || Ok(150),
            || {
                published.store(true, std::sync::atomic::Ordering::SeqCst);
                Ok(())
            }
        )
        .is_err());
    assert!(!published.load(std::sync::atomic::Ordering::SeqCst));
    assert_eq!(
        pending_owner
            .trust()
            .unwrap()
            .verify(&receipt, 150, None)
            .err(),
        Some(PluginError::ReleaseRevoked)
    );
    assert_eq!(
        client(&dir).trust().verify(&receipt, 150, None).err(),
        Some(PluginError::ReleaseRevoked)
    );
}

#[test]
fn shared_market_final_authority_rechecks_time_and_exact_root() {
    use desktop_core::plugins::host::marketplace::SharedMarketplace;
    let dir = tempfile::tempdir().unwrap();
    let shared = SharedMarketplace::new(client(&dir));
    let (envelope, files) = fixture();
    shared
        .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
        .unwrap();
    let receipt = &envelope.releases[0];
    let root = shared
        .cached()
        .unwrap()
        .plugin_root_bytes("fixture-engineering")
        .unwrap()
        .to_vec();
    assert_eq!(
        shared
            .with_install_authority(receipt, b"different-root", || Ok(150), || Ok(()))
            .err(),
        Some(PluginError::ArtifactMismatch)
    );
    assert_eq!(
        shared
            .with_install_authority(receipt, &root, || Ok(201), || Ok(()))
            .err(),
        Some(PluginError::ReleaseExpired)
    );
    assert_eq!(
        shared
            .with_install_authority(receipt, &root, || Ok(150), || Ok(7))
            .unwrap(),
        7
    );
}

#[test]
#[ignore = "requires exact historical and replacement signed marketplace trees"]
fn retired_scope_replays_history_without_authorizing_old_market() {
    fn tree(root: &std::path::Path) -> BTreeMap<String, Vec<u8>> {
        fn visit(
            root: &std::path::Path,
            path: &std::path::Path,
            files: &mut BTreeMap<String, Vec<u8>>,
        ) {
            for entry in std::fs::read_dir(path).unwrap() {
                let entry = entry.unwrap();
                assert!(!entry.file_type().unwrap().is_symlink());
                if entry.path().is_dir() {
                    visit(root, &entry.path(), files);
                } else if entry.file_name() != "review.json" {
                    files.insert(
                        entry
                            .path()
                            .strip_prefix(root)
                            .unwrap()
                            .to_str()
                            .unwrap()
                            .replace('\\', "/"),
                        std::fs::read(entry.path()).unwrap(),
                    );
                }
            }
        }
        let mut files = BTreeMap::new();
        visit(root, root, &mut files);
        files
    }
    let old = tree(&std::path::PathBuf::from(
        std::env::var("HISTORICAL_MARKET_ROOT").unwrap(),
    ));
    let next = tree(&std::path::PathBuf::from(
        std::env::var("CANDIDATE_MARKET_ROOT").unwrap(),
    ));
    let old_envelope: SignedMarketplaceV1 = serde_json::from_slice(&old[SNAPSHOT_PATH]).unwrap();
    let now = old_envelope.not_before + 1;
    let mut policy: serde_json::Value = serde_json::from_slice(include_bytes!(
        "../resources/plugins/publisher-trust.v1.json"
    ))
    .unwrap();
    for field in ["releasePackages", "marketplacePackages"] {
        policy["publishers"]["rfem-publisher-v1"]["scope"][field]
            .as_array_mut()
            .unwrap()
            .push(serde_json::json!("rfem-timber-engineering"));
    }
    let original =
        PublisherTrust::from_protected_policy(&serde_json::to_vec(&policy).unwrap()).unwrap();
    let dir = tempfile::tempdir().unwrap();
    let source = OfficialSourceV1::approved();
    let mut client = MarketplaceClient::open(dir.path(), original).unwrap();
    client
        .refresh_tree(&source, COMMIT, old.clone(), now)
        .unwrap();
    drop(client);
    let mut upgraded = MarketplaceClient::open(dir.path(), PublisherTrust::production()).unwrap();
    assert!(upgraded.cached().is_none());
    assert_eq!(
        upgraded.refresh_tree(&source, COMMIT, old, now).err(),
        Some(PluginError::UntrustedRelease)
    );
    let next_envelope: SignedMarketplaceV1 = serde_json::from_slice(&next[SNAPSHOT_PATH]).unwrap();
    let snapshot = upgraded
        .refresh_tree(&source, COMMIT, next, next_envelope.not_before + 1)
        .unwrap();
    assert!(snapshot.plugin_root_bytes("dlubal-rhino").is_some());
    assert!(snapshot
        .plugin_root_bytes("rfem-timber-engineering")
        .is_none());
    drop(upgraded);
    assert!(
        MarketplaceClient::open(dir.path(), PublisherTrust::production())
            .unwrap()
            .cached()
            .is_some()
    );
    let log = dir.path().join("market-trust.jsonl");
    let raw = std::fs::read_to_string(&log).unwrap();
    let mut line: serde_json::Value = serde_json::from_str(raw.lines().last().unwrap()).unwrap();
    line["payload"]["statements"][0]["envelope"]["signature"] = serde_json::json!("0".repeat(128));
    line["payloadSha256"] = serde_json::json!(sha256(&canonical_bytes(&line["payload"]).unwrap()));
    let mut bytes = canonical_bytes(&line).unwrap();
    bytes.push(b'\n');
    std::fs::write(&log, bytes).unwrap();
    assert!(MarketplaceClient::open(dir.path(), PublisherTrust::production()).is_err());
}

async fn settled_skill_package(
    manager: &std::sync::Arc<desktop_core::plugins::manager::PluginManager>,
    operation: desktop_core::plugins::operation::PluginOperationV3,
) -> desktop_core::plugins::local_skill_package::LocalPackageView {
    use desktop_core::plugins::operation::PluginOperationStateV2;
    let id = uuid::Uuid::parse_str(&operation.operation_id).unwrap();
    tokio::time::timeout(std::time::Duration::from_secs(10), async {
        loop {
            let op = manager.get_operation(id).unwrap();
            if !matches!(
                op.state,
                PluginOperationStateV2::Queued | PluginOperationStateV2::Running
            ) {
                assert_eq!(
                    op.state,
                    PluginOperationStateV2::Succeeded,
                    "{:?}",
                    op.error
                );
                break;
            }
            tokio::time::sleep(std::time::Duration::from_millis(1)).await;
        }
    })
    .await
    .unwrap();
    let view = manager
        .list_local_packages()
        .unwrap()
        .into_iter()
        .find(|item| item.package_id == operation.package_id)
        .unwrap();
    assert!(!view.enabled, "installing a skill must not enable it");
    view
}
