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
use desktop_core::plugins::host as transaction_host;
#[path = "fixtures/plugins/transactions.rs"]
mod transactions;

#[test]
fn signed_preview_requires_canonical_original_bytes() {
    for preview in [
        br#"{ "normalizationVersion":1,"tools":[]}"#.to_vec(),
        br#"{"normalizationVersion":1,"tools":[],"tools":[]}"#.to_vec(),
    ] {
        let root = tempfile::tempdir().unwrap();
        let installer = Installer::open(root.path()).unwrap();
        let (verified, archive) = fixtures::signed_archive_with_preview(Some(preview));
        let source = root.path().join("signed-noncanonical.zip");
        fs::write(&source, archive).unwrap();
        assert_eq!(
            installer
                .install(
                    &source,
                    &verified,
                    &format!("ci_{}", "a".repeat(32)),
                    "si_fixture",
                    &AtomicBool::new(false),
                )
                .err(),
            Some(PluginError::Tampered),
            "valid signature and matching file inventory cannot authorize a noncanonical preview"
        );
    }
}

#[test]
fn reinstall_at_a_different_acceptance_time_recovers_current_truth() {
    use desktop_core::plugins::host::installer::PackageInstallOperationContext;
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, raw, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let connector = format!("ci_{}", "2".repeat(32));
    for accepted_at in [10, 11] {
        installer
            .install_package(
                &verified,
                &bytes,
                &PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &connector,
                    expected_revision: installer.records().unwrap().revision,
                    accepted_at,
                    trusted_plugin_root: &raw,
                    report_stage: |_| {},
                },
            )
            .unwrap();
    }
    drop(installer);
    let reopened = Installer::open(root.path()).unwrap();
    reopened
        .recover()
        .expect("historical terminal acceptance cannot invalidate a legitimate reinstall");
    let record = &reopened.package_records().unwrap()[0];
    assert_eq!(
        serde_json::to_value(&record.acceptance).unwrap()["acceptedAt"],
        serde_json::json!(11)
    );
    reopened.verify_package_record(record, &trust).unwrap();
}

#[test]
fn active_package_journal_never_recovers_tampered_assets_as_success() {
    use desktop_core::plugins::host::{
        installer::PackageInstallOperationContext,
        trust::{canonical_bytes, sha256},
    };
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, raw, _, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let operation = uuid::Uuid::new_v4();
    let connector = format!("ci_{}", "1".repeat(32));
    installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: operation,
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &raw,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let log = root
        .path()
        .join("journals")
        .join(format!("{operation}.jsonl"));
    let content = fs::read_to_string(&log).unwrap();
    let mut last: serde_json::Value =
        serde_json::from_str(content.lines().last().unwrap()).unwrap();
    last["payload"]["phase"] = serde_json::json!("publishing");
    last["payloadSha256"] = serde_json::json!(sha256(&canonical_bytes(&last["payload"]).unwrap()));
    let mut line = canonical_bytes(&last).unwrap();
    line.push(b'\n');
    fs::OpenOptions::new()
        .append(true)
        .open(&log)
        .unwrap()
        .write_all(&line)
        .unwrap();
    fs::write(
        installer
            .package_path(verified.manifest())
            .unwrap()
            .join("NOTICES.txt"),
        b"tampered-current-assets",
    )
    .unwrap();
    assert_eq!(installer.recover(), Err(PluginError::Tampered));
    assert!(installer.package_records().unwrap()[0].enabled);
    let final_line = fs::read_to_string(&log).unwrap();
    let payload: serde_json::Value =
        serde_json::from_str(final_line.lines().last().unwrap()).unwrap();
    assert_eq!(payload["payload"]["phase"], serde_json::json!("publishing"));
}

#[test]
fn terminal_package_journals_do_not_grow_on_repeated_recovery() {
    use desktop_core::plugins::host::installer::{
        InstallProgressStage, PackageInstallOperationContext,
    };
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, raw, _, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let connector = format!("ci_{}", "3".repeat(32));
    let complete = uuid::Uuid::new_v4();
    installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: complete,
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &raw,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let cancelled = AtomicBool::new(false);
    let aborted = uuid::Uuid::new_v4();
    let (candidate, candidate_bytes, candidate_root, _, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.2.0");
    assert!(matches!(
        installer.install_package(
            &candidate,
            &candidate_bytes,
            &PackageInstallOperationContext {
                cancelled: &cancelled,
                operation_id: aborted,
                connector_id: &connector,
                expected_revision: 2,
                accepted_at: 11,
                trusted_plugin_root: &candidate_root,
                report_stage: |stage| {
                    if stage == InstallProgressStage::Verifying {
                        cancelled.store(true, std::sync::atomic::Ordering::Release);
                    }
                }
            }
        ),
        Err(PluginError::OperationCancelled)
    ));
    cancelled.store(false, std::sync::atomic::Ordering::Release);
    let discarded = uuid::Uuid::new_v4();
    assert!(matches!(
        installer.install_package(
            &candidate,
            &candidate_bytes,
            &PackageInstallOperationContext {
                cancelled: &cancelled,
                operation_id: discarded,
                connector_id: &connector,
                expected_revision: 2,
                accepted_at: 11,
                trusted_plugin_root: &candidate_root,
                report_stage: |stage| {
                    if stage == InstallProgressStage::Verifying {
                        cancelled.store(true, std::sync::atomic::Ordering::Release);
                    }
                }
            }
        ),
        Err(PluginError::OperationCancelled)
    ));
    let partial = installer.package_path(candidate.manifest()).unwrap();
    fs::create_dir(&partial).unwrap();
    fs::write(partial.join("partial"), b"uncommitted").unwrap();
    // No committed record for this aborted transaction: same package identity is historical.
    installer.recover().unwrap();
    let paths = [complete, aborted, discarded]
        .map(|id| root.path().join("journals").join(format!("{id}.jsonl")));
    let lengths = paths
        .each_ref()
        .map(|path| fs::metadata(path).unwrap().len());
    for _ in 0..3 {
        installer.recover().unwrap();
    }
    assert_eq!(
        paths
            .each_ref()
            .map(|path| fs::metadata(path).unwrap().len()),
        lengths,
        "unchanged terminal facts must not append snapshots"
    );
}

#[test]
fn no_engineering_software_or_key_still_commits_enabled_package() {
    use desktop_core::plugins::host::installer::{
        NativeActivationStateV2, PackageInstallOperationContext,
    };
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, trusted_root, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let connector = format!("ci_{}", "a".repeat(32));
    let record = installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &trusted_root,
                report_stage: |_| {},
            },
        )
        .expect("software and Key are not package transaction preconditions");
    assert!(record.enabled && record.software_identity.is_none());
    assert_eq!(
        record.native_activation,
        NativeActivationStateV2::NotRequired
    );
    assert_eq!(record.secret_revision, 0);
    assert_eq!(record.original_receipt.release.startup_envelope_version, 2);
    assert_eq!(installer.package_records().unwrap().len(), 1);
    assert!(installer.records().unwrap().installations.is_empty());
    installer.verify_package_record(&record, &trust).unwrap();
    drop(installer);
    let reopened = Installer::open(root.path()).unwrap();
    reopened.recover().unwrap();
    reopened
        .verify_package_record(&reopened.package_records().unwrap()[0], &trust)
        .unwrap();
}

#[test]
fn same_identity_modified_asset_root_is_rejected_after_full_inventory_validation() {
    use desktop_core::plugins::host::installer::PackageInstallOperationContext;
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, trusted_root, _, _) =
        transactions::signed_package(true, false, "fixture-engineering", false, "0.1.0");
    let connector = format!("ci_{}", "b".repeat(32));
    let result = installer.install_package(
        &verified,
        &bytes,
        &PackageInstallOperationContext {
            cancelled: &AtomicBool::new(false),
            operation_id: uuid::Uuid::new_v4(),
            connector_id: &connector,
            expected_revision: 1,
            accepted_at: 10,
            trusted_plugin_root: &trusted_root,
            report_stage: |_| {},
        },
    );
    assert!(matches!(result, Err(PluginError::ArtifactMismatch)));
    assert!(installer.package_records().unwrap().is_empty());
}

#[test]
fn native_failure_and_post_commit_cancel_preserve_the_trusted_package() {
    use desktop_core::plugins::host::installer::{
        InstallProgressStage, NativeActivationStateV2, PackageInstallOperationContext,
    };
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, trusted_root, trust, _) =
        transactions::signed_package(false, true, "fixture-engineering", false, "0.1.0");
    let connector = format!("ci_{}", "c".repeat(32));
    let cancelled = AtomicBool::new(false);
    let installed = installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &cancelled,
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &trusted_root,
                report_stage: |stage| {
                    if stage == InstallProgressStage::Activating {
                        cancelled.store(true, std::sync::atomic::Ordering::Release);
                    }
                },
            },
        )
        .unwrap();
    assert!(installed.enabled && installed.software_identity.is_none());
    assert_eq!(
        installed.native_activation,
        NativeActivationStateV2::PendingSoftware
    );
    let software = desktop_core::plugins::host::types::SoftwareIdentityV1 {
        safe_identity: "si_fixture".into(),
        display_name: "Synthetic Rhino".into(),
        product: "rhino".into(),
        exact_build: "8.26.25349.19001".into(),
        architecture: "x86_64".into(),
        compatibility: desktop_core::plugins::host::types::Compatibility::Compatible,
    };
    let pending = installer
        .activate_package(&connector, software.clone(), &trust, &cancelled, |_, _| {
            panic!("cancelled activation cannot apply native assets")
        })
        .unwrap();
    assert_eq!(
        pending.native_activation,
        NativeActivationStateV2::PendingSoftware
    );
    cancelled.store(false, std::sync::atomic::Ordering::Release);
    let failed = installer
        .activate_package(
            &connector,
            software,
            &trust,
            &cancelled,
            |record, directory| {
                assert_eq!(record.software_identity, "si_fixture");
                assert_eq!(record.release.startup_envelope_version, 2);
                assert!(directory.join("native/fixture-bridge.yak").exists());
                Err(PluginError::ArtifactMismatch)
            },
        )
        .unwrap();
    assert!(failed.enabled && failed.software_identity.is_some());
    assert_eq!(failed.native_activation, NativeActivationStateV2::Repair);
    assert_eq!(failed.native_error, Some(PluginError::ArtifactMismatch));
    installer.verify_package_record(&failed, &trust).unwrap();
    assert_eq!(installer.package_records().unwrap().len(), 1);
}

#[test]
fn pre_commit_cancel_has_no_installed_or_published_asset() {
    use desktop_core::plugins::host::installer::{
        InstallProgressStage, PackageInstallOperationContext,
    };
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, trusted_root, _, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let cancelled = AtomicBool::new(false);
    let connector = format!("ci_{}", "d".repeat(32));
    let result = installer.install_package(
        &verified,
        &bytes,
        &PackageInstallOperationContext {
            cancelled: &cancelled,
            operation_id: uuid::Uuid::new_v4(),
            connector_id: &connector,
            expected_revision: 1,
            accepted_at: 10,
            trusted_plugin_root: &trusted_root,
            report_stage: |stage| {
                if stage == InstallProgressStage::Publishing {
                    cancelled.store(true, std::sync::atomic::Ordering::Release);
                }
            },
        },
    );
    assert!(matches!(result, Err(PluginError::OperationCancelled)));
    assert!(installer.package_records().unwrap().is_empty());
    assert!(!installer
        .package_path(verified.manifest())
        .unwrap()
        .exists());
}

#[test]
fn mixed_store_preserves_legacy_mutations_and_rejects_conflicting_legacy_install() {
    use desktop_core::plugins::host::installer::PackageInstallOperationContext;
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (old, archive) = fixtures::signed_archive();
    let path = root.path().join("legacy.zip");
    fs::write(&path, archive).unwrap();
    let legacy_connector = format!("ci_{}", "e".repeat(32));
    installer
        .install(
            &path,
            &old,
            &legacy_connector,
            "si_legacy",
            &AtomicBool::new(false),
        )
        .unwrap();
    let (verified, bytes, trusted_root, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let connector = format!("ci_{}", "f".repeat(32));
    installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &connector,
                expected_revision: 2,
                accepted_at: 10,
                trusted_plugin_root: &trusted_root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    installer
        .update_record(&legacy_connector, |r| {
            r.generation = 9;
            Ok(())
        })
        .unwrap();
    assert_eq!(installer.records().unwrap().installations[0].generation, 9);
    installer
        .verify_package_record(&installer.package_records().unwrap()[0], &trust)
        .unwrap();
    // Legacy entry points cannot overwrite the accepted package in the same durable store.
    let path = root.path().join("package.zip");
    fs::write(&path, bytes).unwrap();
    assert!(matches!(
        installer.install(
            &path,
            &verified,
            &connector,
            "si_fake",
            &AtomicBool::new(false)
        ),
        Err(PluginError::RevisionConflict)
    ));
    assert!(installer.package_records().unwrap()[0].enabled);
}

#[test]
fn half_record_and_journal_readback_never_invents_success_or_trust() {
    use desktop_core::plugins::host::installer::PackageInstallOperationContext;
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, trusted_root, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let connector = format!("ci_{}", "7".repeat(32));
    let operation = uuid::Uuid::new_v4();
    let record = installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: operation,
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &trusted_root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    fs::OpenOptions::new()
        .append(true)
        .open(root.path().join("installations.jsonl"))
        .unwrap()
        .write_all(b"{\"incomplete\":")
        .unwrap();
    fs::OpenOptions::new()
        .append(true)
        .open(
            root.path()
                .join("journals")
                .join(format!("{operation}.jsonl")),
        )
        .unwrap()
        .write_all(b"{\"incomplete\":")
        .unwrap();
    drop(installer);
    let reopened = Installer::open(root.path()).unwrap();
    reopened.recover().unwrap();
    assert_eq!(reopened.package_records().unwrap().len(), 1);
    reopened.verify_package_record(&record, &trust).unwrap();
    // A complete package with no durable record cannot become installed through recovery.
    drop(reopened);
    fs::remove_file(root.path().join("installations.jsonl")).unwrap();
    let reopened = Installer::open(root.path()).unwrap();
    reopened.recover().unwrap();
    assert!(reopened.package_records().unwrap().is_empty());
}

#[test]
fn installed_readback_rejects_same_identity_host_root_mismatch_and_reinstall_preserves_disabled() {
    use desktop_core::plugins::host::{
        installer::PackageInstallOperationContext,
        marketplace::InstallationAcceptanceV1,
        trust::{canonical_bytes, sha256},
    };
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, trusted_root, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let connector = format!("ci_{}", "6".repeat(32));
    let record = installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &trusted_root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let mut mismatched = record.clone();
    mismatched.trusted_plugin_root.push('\n');
    mismatched.acceptance = InstallationAcceptanceV1::accept_package(
        &verified,
        10,
        mismatched.trusted_plugin_root.as_bytes(),
    )
    .unwrap();
    assert_eq!(
        installer.verify_package_record(&mismatched, &trust),
        Err(PluginError::ArtifactMismatch)
    );
    let log = root.path().join("installations.jsonl");
    let content = fs::read_to_string(&log).unwrap();
    let mut latest: serde_json::Value =
        serde_json::from_str(content.lines().last().unwrap()).unwrap();
    latest["payload"]["installations"][0]["record"]["enabled"] = serde_json::json!(false);
    latest["payloadSha256"] =
        serde_json::json!(sha256(&canonical_bytes(&latest["payload"]).unwrap()));
    let mut line = canonical_bytes(&latest).unwrap();
    line.push(b'\n');
    fs::OpenOptions::new()
        .append(true)
        .open(&log)
        .unwrap()
        .write_all(&line)
        .unwrap();
    let again = installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &connector,
                expected_revision: 2,
                accepted_at: 10,
                trusted_plugin_root: &trusted_root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    assert!(!again.enabled);
    installer.verify_package_record(&again, &trust).unwrap();
}

#[test]
fn recovery_rejects_journal_trust_binding_that_differs_from_committed_package() {
    use desktop_core::plugins::host::{
        installer::PackageInstallOperationContext,
        marketplace::InstallationAcceptanceV1,
        trust::{canonical_bytes, sha256},
    };
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, trusted_root, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let connector = format!("ci_{}", "5".repeat(32));
    let operation = uuid::Uuid::new_v4();
    let record = installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: operation,
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &trusted_root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let log = root
        .path()
        .join("journals")
        .join(format!("{operation}.jsonl"));
    let content = fs::read_to_string(&log).unwrap();
    let mut latest: serde_json::Value =
        serde_json::from_str(content.lines().last().unwrap()).unwrap();
    let mut modified = trusted_root;
    modified.push(b'\n');
    latest["payload"]["record"]["trustedPluginRoot"] =
        serde_json::json!(std::str::from_utf8(&modified).unwrap());
    latest["payload"]["record"]["acceptance"] = serde_json::to_value(
        InstallationAcceptanceV1::accept_package(&verified, 10, &modified).unwrap(),
    )
    .unwrap();
    latest["payload"]["phase"] = serde_json::json!("publishing");
    latest["payloadSha256"] =
        serde_json::json!(sha256(&canonical_bytes(&latest["payload"]).unwrap()));
    let mut line = canonical_bytes(&latest).unwrap();
    line.push(b'\n');
    fs::OpenOptions::new()
        .append(true)
        .open(&log)
        .unwrap()
        .write_all(&line)
        .unwrap();
    assert_eq!(installer.recover(), Err(PluginError::ArtifactMismatch));
    installer.verify_package_record(&record, &trust).unwrap();
}

#[test]
fn invalid_signed_secret_configuration_is_rejected_before_package_commit() {
    use desktop_core::plugins::host::installer::PackageInstallOperationContext;
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified,bytes,trusted_root,_,_)=transactions::signed_package_with_configuration(false,false,"dlubal-rfem",true,"0.2.0",Some(br#"{"type":"object","additionalProperties":false,"required":["dlubal-api-key"],"properties":{"dlubal-api-key":{"type":"string","writeOnly":true}}}"#.to_vec()));
    let connector = format!("ci_{}", "4".repeat(32));
    let result = installer.install_package(
        &verified,
        &bytes,
        &PackageInstallOperationContext {
            cancelled: &AtomicBool::new(false),
            operation_id: uuid::Uuid::new_v4(),
            connector_id: &connector,
            expected_revision: 1,
            accepted_at: 10,
            trusted_plugin_root: &trusted_root,
            report_stage: |_| {},
        },
    );
    assert!(matches!(result, Err(PluginError::InvalidContract)));
    assert!(installer.package_records().unwrap().is_empty());
}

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
    let latest_snapshot = fs::read_to_string(journal.with_extension("jsonl"))
        .unwrap()
        .lines()
        .last()
        .unwrap()
        .to_owned();
    assert_eq!(
        serde_json::from_str::<serde_json::Value>(&latest_snapshot).unwrap()["payload"]["phase"],
        "aborted"
    );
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
