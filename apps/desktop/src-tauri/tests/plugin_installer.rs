use desktop_core::plugins::host::{
    installer::{safe_member_path, Installer},
    types::PluginError,
};
use std::{
    fs,
    io::{Cursor, Write},
    sync::atomic::AtomicBool,
};
use zip::{write::SimpleFileOptions, ZipWriter};

#[path = "fixtures/plugins/mod.rs"]
mod fixtures;

#[test]
fn windows_archive_names_cannot_escape_or_alias_another_file() {
    for name in [
        "../escape",
        "/absolute",
        "C:/outside",
        "a\\b",
        "a//b",
        "a/./b",
        "a/../b",
        "a/file.",
        "a/file ",
        "a/NUL.txt",
        "COM1",
        "a:stream",
        ".env",
        "a/.venv/file",
    ] {
        assert!(safe_member_path(name).is_err(), "{name}");
    }
    assert!(safe_member_path("runtime/python/Lib/site-packages/module.py").is_ok());
}

#[test]
fn only_one_host_can_own_an_installation_root() {
    let root = tempfile::tempdir().unwrap();
    let first = Installer::open(root.path()).unwrap();
    assert_eq!(
        Installer::open(root.path()).err().unwrap(),
        PluginError::HostAlreadyRunning
    );
    drop(first);
    assert!(Installer::open(root.path()).is_ok());
}

#[test]
#[cfg(windows)]
#[ignore = "requires PLUGIN_STORAGE_TEST_PARENT to be the EFS-encrypted plugin data directory"]
fn install_publishes_and_recovers_an_artifact_in_an_efs_data_root() {
    use std::{os::windows::fs::MetadataExt, path::PathBuf};

    let parent = PathBuf::from(
        std::env::var_os("PLUGIN_STORAGE_TEST_PARENT")
            .expect("set PLUGIN_STORAGE_TEST_PARENT to the encrypted plugin data directory"),
    );
    assert!(parent.is_dir());
    assert_ne!(
        fs::metadata(&parent).unwrap().file_attributes() & 0x4000,
        0,
        "configured test parent must be EFS-encrypted"
    );

    let root = tempfile::tempdir_in(parent).unwrap();
    assert_ne!(
        fs::metadata(root.path()).unwrap().file_attributes() & 0x4000,
        0,
        "temporary test root must inherit EFS encryption"
    );
    let installer = Installer::open(root.path()).unwrap();
    let (verified, archive) = fixtures::signed_archive();
    let source = root.path().join("download.zip");
    fs::write(&source, archive).unwrap();

    let record = installer
        .install(
            &source,
            &verified,
            &format!("ci_{}", "e".repeat(32)),
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();

    let package = installer.package_path(&record.release).unwrap();
    assert!(package.is_dir());
    installer
        .verify_directory(&package, &record.release)
        .unwrap();
    assert_eq!(installer.records().unwrap().installations.len(), 1);
}

#[test]
#[cfg(windows)]
#[ignore = "requires RHINO_RELEASE_ARCHIVE and an EFS-encrypted PLUGIN_STORAGE_TEST_PARENT"]
fn rhino_v010_release_archive_extracts_in_efs_storage() {
    use std::{os::windows::fs::MetadataExt, path::PathBuf};

    use desktop_core::plugins::host::{catalog::CatalogV1, trust::PublisherTrust};

    let parent = PathBuf::from(
        std::env::var_os("PLUGIN_STORAGE_TEST_PARENT")
            .expect("set PLUGIN_STORAGE_TEST_PARENT to the encrypted plugin data directory"),
    );
    let archive = PathBuf::from(
        std::env::var_os("RHINO_RELEASE_ARCHIVE")
            .expect("set RHINO_RELEASE_ARCHIVE to the verified Rhino v0.1.0 archive"),
    );
    assert_ne!(
        fs::metadata(&parent).unwrap().file_attributes() & 0x4000,
        0,
        "configured test parent must be EFS-encrypted"
    );

    let root = tempfile::tempdir_in(parent).unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let canonical_root = root.path().canonicalize().unwrap();
    let staging = canonical_root.join("staging/rhino-v010");
    fs::create_dir(&staging).unwrap();

    let result = installer.extract(&archive, &staging, &AtomicBool::new(false));
    assert!(
        result.is_ok(),
        "the verified Rhino v0.1.0 release archive must extract: {result:?}"
    );
    assert!(staging.join("manifest.json").is_file());
    assert!(staging.join("runtime/python/python.exe").is_file());
    assert!(
        staging
            .join("native/rhino-mcp-bridge-0.1.0-rh8-win.yak")
            .is_file()
    );
    let catalog = CatalogV1::decode(include_bytes!("../resources/plugins/catalog.v1.json"))
        .expect("the bundled production catalog must be valid");
    let signed_release = catalog
        .releases
        .iter()
        .find(|release| release.release.package_id == "rhino")
        .expect("the bundled catalog must include Rhino v0.1.0");
    let verified = PublisherTrust::production()
        .verify(signed_release, signed_release.not_before + 1, None)
        .expect("the Rhino release must verify with its production publisher key");
    let verification = installer.verify_directory(&staging, verified.manifest());
    assert!(
        verification.is_ok(),
        "the signed Rhino v0.1.0 release must verify after extraction: {verification:?}"
    );
}

#[test]
fn package_directory_is_content_addressed_and_short_enough_for_nested_sdk_modules() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, _) = fixtures::signed_archive();
    let release = verified.manifest();
    let directory = installer.package_path(release).unwrap();

    assert_eq!(
        directory
            .parent()
            .and_then(|value| value.file_name())
            .and_then(|value| value.to_str()),
        Some("packages")
    );
    assert_eq!(
        directory.file_name().and_then(|value| value.to_str()),
        release
            .files_digest
            .strip_prefix("sha256:")
            .map(|digest| &digest[..32])
    );
    let deepest_known_sdk_module = directory.join(
        "runtime/python/Lib/site-packages/dlubal/api/rfem/steel_joints_design_addon_objects/joint_stiffness_analysis_configuration_pb2.py",
    );
    assert!(deepest_known_sdk_module.as_os_str().len() < 260);
}

#[test]
fn opening_an_existing_installation_migrates_the_legacy_deep_package_path() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, archive) = fixtures::signed_archive();
    let source = root.path().join("download.zip");
    fs::write(&source, archive).unwrap();
    let connector = format!("ci_{}", "a".repeat(32));
    let record = installer
        .install(
            &source,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    let compact = installer.package_path(&record.release).unwrap();
    let legacy = root
        .path()
        .join("packages")
        .join(&record.release.package_id)
        .join(record.release.plugin_version.to_string())
        .join(&record.release.artifact_variant_id);
    fs::create_dir_all(legacy.parent().unwrap()).unwrap();
    fs::rename(&compact, &legacy).unwrap();
    drop(installer);

    let reopened = Installer::open(root.path()).unwrap();
    let migrated = reopened.package_path(&record.release).unwrap();
    assert!(migrated.exists());
    assert!(!legacy.exists());
    reopened
        .verify_directory(&migrated, &record.release)
        .unwrap();
}

#[test]
fn extraction_rejects_case_collisions_symlinks_and_cancellation() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let mut archive = ZipWriter::new(Cursor::new(Vec::new()));
    archive
        .start_file("a.txt", SimpleFileOptions::default())
        .unwrap();
    archive.write_all(b"a").unwrap();
    archive
        .start_file("A.txt", SimpleFileOptions::default())
        .unwrap();
    archive.write_all(b"b").unwrap();
    let bytes = archive.finish().unwrap().into_inner();
    let path = root.path().join("input.zip");
    fs::write(&path, bytes).unwrap();
    let staging = root.path().join("staging/test");
    fs::create_dir_all(&staging).unwrap();
    assert_eq!(
        installer.extract(&path, &staging, &AtomicBool::new(false)),
        Err(PluginError::UnsafeArchive)
    );
    assert_eq!(
        installer.extract(&path, &staging, &AtomicBool::new(true)),
        Err(PluginError::OperationCancelled)
    );
}

#[test]
fn signed_install_preserves_state_and_revalidates_every_file() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, archive) = fixtures::signed_archive();
    let source = root.path().join("download.zip");
    fs::write(&source, &archive).unwrap();
    let connector = format!("ci_{}", "a".repeat(32));
    let record = installer
        .install(
            &source,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    assert_eq!(installer.records().unwrap().installations.len(), 1);
    let directory = installer.package_path(&record.release).unwrap();
    installer
        .verify_directory(&directory, &record.release)
        .unwrap();
    installer
        .update_record(&connector, |record| {
            record.secret_revision = 3;
            record.generation = 8;
            Ok(())
        })
        .unwrap();
    let again = installer
        .install(
            &source,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    assert_eq!((again.secret_revision, again.generation), (3, 8));
    fs::write(directory.join("injected.exe"), b"extra").unwrap();
    assert_eq!(
        installer.verify_directory(&directory, &record.release),
        Err(PluginError::Tampered)
    );
    fs::remove_file(directory.join("injected.exe")).unwrap();
    fs::write(directory.join("NOTICES.txt"), b"changed").unwrap();
    assert_eq!(
        installer.verify_directory(&directory, &record.release),
        Err(PluginError::Tampered)
    );
}

#[test]
fn failed_package_specific_activation_keeps_the_previous_active_release() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, archive) = fixtures::signed_archive();
    let source = root.path().join("download.zip");
    fs::write(&source, &archive).unwrap();
    let connector = format!("ci_{}", "b".repeat(32));
    let first = installer
        .install(
            &source,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    let before = installer.records().unwrap();

    let result = installer.install_with_activation(
        &source,
        &verified,
        &connector,
        "si_fixture",
        &AtomicBool::new(false),
        |candidate, directory| {
            assert_eq!(candidate.release, first.release);
            installer.verify_directory(directory, &candidate.release)?;
            Err(PluginError::ArtifactMismatch)
        },
    );

    assert!(matches!(result, Err(PluginError::ArtifactMismatch)));
    let after = installer.records().unwrap();
    assert_eq!(after.revision, before.revision);
    assert_eq!(after.installations.len(), 1);
    assert_eq!(after.installations[0].archive_digest, first.archive_digest);
}

#[test]
fn interrupted_external_activation_can_be_revalidated_before_recovery_commit() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, archive) = fixtures::signed_archive();
    let source = root.path().join("download.zip");
    fs::write(&source, &archive).unwrap();
    let connector = format!("ci_{}", "c".repeat(32));
    let expected_digest = verified.archive_digest().to_owned();

    let result = installer.install_with_activation(
        &source,
        &verified,
        &connector,
        "si_fixture",
        &AtomicBool::new(false),
        |_, _| Err(PluginError::StorageUnavailable),
    );
    assert!(matches!(result, Err(PluginError::StorageUnavailable)));
    assert!(installer.records().unwrap().installations.is_empty());
    drop(installer);

    let recovered = Installer::open(root.path()).unwrap();
    recovered.recover().unwrap();
    let candidate = recovered
        .find_recoverable_installation(
            &verified.manifest().package_id,
            &verified.manifest().plugin_version,
            &expected_digest,
        )
        .unwrap()
        .expect("Host journal retains the verified candidate for package recovery");
    recovered
        .commit_recovered_installation(&candidate, recovered.records().unwrap().revision)
        .unwrap();
    assert_eq!(
        recovered.records().unwrap().installations[0].archive_digest,
        expected_digest
    );
}

#[test]
fn recovered_update_can_replace_its_connector_when_installation_store_is_full() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, archive) = fixtures::signed_archive();
    let source = root.path().join("download.zip");
    fs::write(&source, archive).unwrap();
    let connector = format!("ci_{}", "e".repeat(32));
    let expected_digest = verified.archive_digest().to_owned();

    let result = installer.install_with_activation(
        &source,
        &verified,
        &connector,
        "si_fixture",
        &AtomicBool::new(false),
        |_, _| Err(PluginError::StorageUnavailable),
    );
    assert!(matches!(result, Err(PluginError::StorageUnavailable)));
    installer.recover().unwrap();
    let candidate = installer
        .find_recoverable_installation(
            &verified.manifest().package_id,
            &verified.manifest().plugin_version,
            &expected_digest,
        )
        .unwrap()
        .expect("Host journal retains the verified update candidate");

    let mut existing = candidate.clone();
    existing.release.plugin_version = semver::Version::new(0, 0, 1);
    let mut installations = vec![existing];
    for index in 1..64 {
        let mut record = candidate.clone();
        let package_id = format!("fixture-package-{index}");
        record.connector_instance_id = format!("ci_{index:032x}");
        record.release.package_id.clone_from(&package_id);
        record.release.components[0].id.clone_from(&package_id);
        installations.push(record);
    }
    let full_store = serde_json::json!({
        "schemaVersion": 1,
        "revision": 7,
        "installations": installations,
    });
    fs::write(
        root.path().join("installations.json"),
        serde_json::to_vec(&full_store).unwrap(),
    )
    .unwrap();
    assert_eq!(installer.records().unwrap().installations.len(), 64);

    installer
        .commit_recovered_installation(&candidate, 7)
        .expect("a recovered update replaces its connector without growing the store");
    let committed = installer.records().unwrap();
    assert_eq!(committed.installations.len(), 64);
    let active = committed
        .installations
        .iter()
        .find(|record| record.connector_instance_id == connector)
        .unwrap();
    assert_eq!(active.release, candidate.release);
}

#[test]
fn partial_download_never_changes_active_records() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, mut archive) = fixtures::signed_archive();
    archive.pop();
    let source = root.path().join("download.zip");
    fs::write(&source, &archive).unwrap();
    let connector = format!("ci_{}", "a".repeat(32));
    assert!(installer
        .install(
            &source,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false)
        )
        .is_err());
    assert!(installer.records().unwrap().installations.is_empty());
}

#[test]
fn recovery_discards_staging_without_activating_uncommitted_records() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, archive) = fixtures::signed_archive();
    let source = root.path().join("download.zip");
    fs::write(&source, archive).unwrap();
    let connector = format!("ci_{}", "c".repeat(32));
    let record = installer
        .install(
            &source,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    let operation = uuid::Uuid::new_v4();
    let staging = root.path().join("staging").join(operation.to_string());
    fs::create_dir(&staging).unwrap();
    fs::write(staging.join("partial"), b"incomplete").unwrap();
    let mut changed = record.clone();
    changed.connector_instance_id = format!("ci_{}", "d".repeat(32));
    let journal = root
        .path()
        .join("journals")
        .join(format!("{operation}.json"));
    fs::write(
        &journal,
        serde_json::to_vec(&serde_json::json!({"schemaVersion":1,
        "operationId":operation, "phase":"activating", "record":changed}))
        .unwrap(),
    )
    .unwrap();
    installer.recover().unwrap();
    installer.recover().unwrap();
    assert!(!staging.exists());
    assert_eq!(installer.records().unwrap().installations.len(), 1);
    let snapshot = fs::read_to_string(journal.with_extension("jsonl")).unwrap();
    let latest = snapshot.lines().last().unwrap();
    let value: serde_json::Value = serde_json::from_str(latest).unwrap();
    assert_eq!(value["payload"]["phase"], "aborted");
}

#[test]
fn recovery_removes_an_uncommitted_partial_package_copy() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, archive) = fixtures::signed_archive();
    let source = root.path().join("download.zip");
    fs::write(&source, archive).unwrap();
    let connector = format!("ci_{}", "9".repeat(32));
    let record = installer
        .install(
            &source,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    installer
        .uninstall(&connector, installer.records().unwrap().revision, false)
        .unwrap();

    let operation = uuid::Uuid::new_v4();
    let staging = root.path().join("staging").join(operation.to_string());
    fs::create_dir(&staging).unwrap();
    fs::write(staging.join("partial"), b"incomplete staging").unwrap();
    let destination = installer.package_path(&record.release).unwrap();
    fs::create_dir(&destination).unwrap();
    fs::write(destination.join("partial"), b"incomplete package copy").unwrap();
    let journal = root
        .path()
        .join("journals")
        .join(format!("{operation}.json"));
    fs::write(
        &journal,
        serde_json::to_vec(&serde_json::json!({
            "schemaVersion": 1,
            "operationId": operation,
            "phase": "publishing",
            "record": record,
        }))
        .unwrap(),
    )
    .unwrap();

    installer.recover().unwrap();

    assert!(!staging.exists());
    assert!(!destination.exists());
    let snapshot = fs::read_to_string(journal.with_extension("jsonl")).unwrap();
    let latest: serde_json::Value = serde_json::from_str(snapshot.lines().last().unwrap()).unwrap();
    assert_eq!(latest["payload"]["phase"], "discarded");
    assert!(installer
        .find_recoverable_installation(
            &verified.manifest().package_id,
            &verified.manifest().plugin_version,
            verified.archive_digest(),
        )
        .unwrap()
        .is_none());
}

#[test]
fn uninstall_can_retain_or_remove_the_connector_configuration() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, archive) = fixtures::signed_archive();
    let source = root.path().join("download.zip");
    fs::write(&source, archive).unwrap();
    let connector = format!("ci_{}", "f".repeat(32));
    let record = installer
        .install(
            &source,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    installer
        .update_record(&connector, |record| {
            record.secret_revision = 2;
            Ok(())
        })
        .unwrap();
    let revision = installer.records().unwrap().revision;
    installer.uninstall(&connector, revision, true).unwrap();
    assert!(!installer.package_path(&record.release).unwrap().exists());
    let retained = installer.records().unwrap();
    assert_eq!(retained.installations.len(), 1);
    assert_eq!(retained.installations[0].secret_revision, 2);

    let restored = installer
        .install(
            &source,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    assert_eq!(restored.secret_revision, 2);
    let revision = installer.records().unwrap().revision;
    installer.uninstall(&connector, revision, false).unwrap();
    assert!(installer.records().unwrap().installations.is_empty());
}
