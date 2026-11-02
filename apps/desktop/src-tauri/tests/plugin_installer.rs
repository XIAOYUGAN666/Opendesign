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

#[test]
fn installed_skills_only_project_signed_inventory_bytes_and_reject_tampering() {
    use desktop_core::plugins::host::installer::PackageInstallOperationContext;
    for native in [false, true] {
        let root = tempfile::tempdir().unwrap();
        let installer = Installer::open(root.path()).unwrap();
        let (verified, bytes, raw, trust, _) =
            transactions::signed_package(false, native, "fixture-engineering", false, "0.1.0");
        installer
            .install_package(
                &verified,
                &bytes,
                &PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "4".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &raw,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let record = installer.package_records().unwrap().remove(0);
        let package = installer.package_path(&record.release).unwrap();
        fs::create_dir_all(package.join("skills/unlisted")).unwrap();
        fs::write(
            package.join("skills/unlisted/SKILL.md"),
            b"not in signed inventory",
        )
        .unwrap();
        assert!(installer
            .package_skill_files(&record, &trust)
            .unwrap()
            .is_empty());
        let skills = installer
            .package_skill_files_for_display(&record, &trust)
            .unwrap();
        assert_eq!(skills.len(), 1, "only the signed skill is projected");
        assert_eq!(skills[0].id, "fixture");
        assert_eq!(
            skills[0].files["SKILL.md"],
            b"---\nname: fixture\ndescription: Synthetic fixture skill\n---\nSynthetic fixture skill; engineering runtime not available"
        );
        let wrong_trust = desktop_core::plugins::host::trust::PublisherTrust::new([]);
        assert!(installer
            .package_skill_files_for_display(&record, &wrong_trust)
            .is_err());
        let inventory_path = package.join("files.json");
        let inventory = fs::read(&inventory_path).unwrap();
        fs::write(&inventory_path, b"{}").unwrap();
        assert_eq!(
            installer.package_skill_files_for_display(&record, &trust),
            Err(PluginError::Tampered)
        );
        fs::write(&inventory_path, inventory).unwrap();
        fs::write(package.join("skills/fixture/SKILL.md"), b"tampered").unwrap();
        assert_eq!(
            installer.package_skill_files_for_display(&record, &trust),
            Err(PluginError::Tampered)
        );
    }
}

#[path = "fixtures/plugins/mod.rs"]
mod fixtures;
use desktop_core::plugins::host as transaction_host;
#[path = "fixtures/plugins/transactions.rs"]
mod transactions;

#[test]
fn signed_inventory_larger_than_one_mebibyte_supports_installed_skill_reads() {
    use desktop_core::plugins::host::{
        installer::PackageInstallOperationContext,
        trust::{canonical_bytes, sha256},
    };
    use ed25519_dalek::{Signer, SigningKey};
    use std::{collections::BTreeMap, io::Read};

    let (_, archive, raw, trust, mut receipt) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let mut source = zip::ZipArchive::new(Cursor::new(archive)).unwrap();
    let mut files = BTreeMap::new();
    for index in 0..source.len() {
        let mut member = source.by_index(index).unwrap();
        let mut bytes = Vec::new();
        member.read_to_end(&mut bytes).unwrap();
        files.insert(member.name().to_owned(), bytes);
    }
    // Legal JSON whitespace exercises the real 2 MiB inventory boundary with
    // the same few signed files, not thousands of artificial filesystem writes.
    let mut inventory = vec![b' '; 2 * 1024 * 1024];
    inventory.extend_from_slice(&files["files.json"]);
    assert!(inventory.len() > 1024 * 1024 && inventory.len() < 8 * 1024 * 1024);
    serde_json::from_slice::<serde_json::Value>(&inventory).unwrap();
    receipt.release.files_digest = sha256(&inventory);
    files.insert("files.json".into(), inventory);
    files.insert(
        "release.json".into(),
        canonical_bytes(&receipt.release).unwrap(),
    );
    let mut output = ZipWriter::new(Cursor::new(Vec::new()));
    for (name, bytes) in files {
        output
            .start_file(name, SimpleFileOptions::default())
            .unwrap();
        output.write_all(&bytes).unwrap();
    }
    let bytes = output.finish().unwrap().into_inner();
    receipt.archive.byte_length = bytes.len() as u64;
    receipt.archive.sha256 = sha256(&bytes);
    receipt.signature = SigningKey::from_bytes(&[9; 32])
        .sign(&receipt.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    let verified = trust.verify(&receipt, 10, None).unwrap();
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "8".repeat(32)),
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &raw,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let record = installer.package_records().unwrap().remove(0);
    installer.verify_package_record(&record, &trust).unwrap();
    // This public API first reads the inventory and then reads each skill via
    // package_file: both paths must accept the same authenticated inventory.
    let skills = installer
        .package_skill_files_for_display(&record, &trust)
        .expect("verified inventory above 1 MiB must support inventory-bound package_file reads");
    assert_eq!(skills.len(), 1);
    assert_eq!(
        skills[0].files["SKILL.md"],
        b"---\nname: fixture\ndescription: Synthetic fixture skill\n---\nSynthetic fixture skill; engineering runtime not available"
    );
}

#[test]
fn installation_record_size_limit_remains_one_mebibyte() {
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let mut record = vec![b' '; 1024 * 1024];
    record.extend_from_slice(br#"{"schemaVersion":1,"revision":1,"installations":[]}"#);
    fs::write(root.path().join("installations.json"), record).unwrap();
    assert!(
        matches!(installer.records(), Err(PluginError::Tampered)),
        "raising the inventory limit must not raise the installation record limit"
    );
}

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
    assert!(!installer.package_records().unwrap()[0].enabled);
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
fn installation_does_not_enable_package_without_explicit_user_intent() {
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
    assert!(!record.enabled && record.software_identity.is_none());
    assert_eq!(
        record.native_activation,
        NativeActivationStateV2::NotRequired
    );
    assert_eq!(record.secret_revision, 0);
    assert_eq!(record.original_receipt.release.startup_envelope_version, 3);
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
    assert!(!installed.enabled && installed.software_identity.is_none());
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
                assert_eq!(record.release.startup_envelope_version, 3);
                assert!(directory.join("native/fixture-bridge.yak").exists());
                Err(PluginError::ArtifactMismatch)
            },
        )
        .unwrap();
    assert!(!failed.enabled && failed.software_identity.is_some());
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
    assert!(!installer.package_records().unwrap()[0].enabled);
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
fn opening_does_not_adopt_retired_deep_package_paths() {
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
    let current = reopened.package_path(&record.release).unwrap();
    assert!(!current.exists(), "opening must not migrate retired assets");
    assert!(legacy.exists(), "opening must not delete unowned evidence");
    assert!(reopened
        .verify_directory(&current, &record.release)
        .is_err());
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
fn generic_package_uninstall_removes_installed_truth_and_retains_configuration() {
    use desktop_core::plugins::host::installer::PackageInstallOperationContext;

    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let schema = serde_json::json!({
        "type": "object",
        "additionalProperties": false,
        "properties": { "label": { "type": "string" } }
    });
    let (verified, bytes, raw, trust, _) = transactions::signed_package_with_configuration(
        false,
        false,
        "fixture-engineering",
        false,
        "0.1.0",
        Some(serde_json::to_vec(&schema).unwrap()),
    );
    let connector = format!("ci_{}", "3".repeat(32));
    installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &raw,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let configuration = installer
        .save_configuration(
            "fixture-engineering",
            installer.records().unwrap().revision,
            0,
            &schema,
            serde_json::json!({ "label": "retain-after-uninstall" }),
        )
        .unwrap();
    let package_path = installer.package_path(verified.manifest()).unwrap();
    assert!(package_path.is_dir());
    assert_eq!(installer.package_records().unwrap().len(), 1);

    let operation = uuid::Uuid::new_v4();
    let prepared = installer
        .prepare_package_uninstall(
            "fixture-engineering",
            installer.records().unwrap().revision,
            operation,
            &trust,
        )
        .unwrap();
    let result =
        installer.commit_package_uninstall(operation, prepared.expected_store_revision(), &trust);
    let remaining = installer.package_records().unwrap();
    let retained = installer.configuration("fixture-engineering").unwrap();
    assert_eq!(
        result.as_ref().err(),
        None,
        "generic uninstall must settle installed truth; remaining={}, assets_exist={}, configuration_revision={}",
        remaining.len(),
        package_path.exists(),
        retained.revision
    );
    assert!(remaining.is_empty());
    assert!(!package_path.exists());
    assert_eq!(retained.revision, configuration.revision);
    assert_eq!(
        retained.values,
        serde_json::json!({ "label": "retain-after-uninstall" })
    );
    drop(installer);
    let reopened = Installer::open(root.path()).unwrap();
    reopened.recover().unwrap();
    assert!(reopened.package_records().unwrap().is_empty());
    assert_eq!(
        reopened
            .configuration("fixture-engineering")
            .unwrap()
            .values,
        serde_json::json!({ "label": "retain-after-uninstall" })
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

fn installed_package_for_uninstall() -> (
    tempfile::TempDir,
    Installer,
    transaction_host::trust::PublisherTrust,
    transaction_host::installer::InstallationRecordV2,
) {
    use transaction_host::installer::PackageInstallOperationContext;
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, raw, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let record = installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "4".repeat(32)),
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &raw,
                report_stage: |_| {},
            },
        )
        .unwrap();
    (root, installer, trust, record)
}

#[test]
fn generic_uninstall_retry_rejects_reappeared_assets_after_store_commit() {
    let (_root, installer, trust, record) = installed_package_for_uninstall();
    let operation = uuid::Uuid::new_v4();
    let prepared = installer
        .prepare_package_uninstall("fixture-engineering", 2, operation, &trust)
        .unwrap();
    let committed = installer
        .commit_package_uninstall(operation, prepared.expected_store_revision(), &trust)
        .unwrap();
    let destination = installer.package_path(&record.release).unwrap();
    fs::create_dir(&destination).unwrap();
    fs::write(
        destination.join("foreign.txt"),
        b"not-authorized-by-old-journal",
    )
    .unwrap();

    assert!(
        installer
            .commit_package_uninstall(operation, committed.expected_store_revision(), &trust)
            .is_err(),
        "a completed cleanup cannot report success with newly appeared unowned assets"
    );
    assert_eq!(
        fs::read(destination.join("foreign.txt")).unwrap(),
        b"not-authorized-by-old-journal"
    );
}

#[test]
fn generic_uninstall_prepare_failure_keeps_assets_configuration_and_store() {
    for damaged_schema in [false, true] {
        let (root, installer, trust, record) = installed_package_for_uninstall();
        let operation = uuid::Uuid::new_v4();
        let destination = installer.package_path(&record.release).unwrap();
        if damaged_schema {
            fs::write(destination.join("configuration.schema.json"), b"{}").unwrap();
        } else {
            fs::create_dir(
                root.path()
                    .join("journals")
                    .join(format!("{operation}.jsonl")),
            )
            .unwrap();
        }
        let before = fs::read(root.path().join("installations.jsonl")).unwrap();
        assert!(installer
            .prepare_package_uninstall("fixture-engineering", 2, operation, &trust)
            .is_err());
        assert!(destination.is_dir());
        assert_eq!(installer.package_records().unwrap().len(), 1);
        assert_eq!(
            fs::read(root.path().join("installations.jsonl")).unwrap(),
            before
        );
        assert_eq!(
            installer
                .configuration("fixture-engineering")
                .unwrap()
                .revision,
            0
        );
    }
}

#[test]
fn generic_uninstall_retained_schema_and_inventory_require_signed_provenance() {
    use transaction_host::trust::{canonical_bytes, sha256};
    for tamper in ["schema", "inventory", "root", "signature"] {
        let (root, installer, trust, _) = installed_package_for_uninstall();
        let operation = uuid::Uuid::new_v4();
        installer
            .prepare_package_uninstall("fixture-engineering", 2, operation, &trust)
            .unwrap();
        installer
            .commit_package_uninstall(operation, 2, &trust)
            .unwrap();
        let log = root
            .path()
            .join("journals")
            .join(format!("{operation}.jsonl"));
        let content = fs::read_to_string(&log).unwrap();
        let mut last: serde_json::Value =
            serde_json::from_str(content.lines().last().unwrap()).unwrap();
        match tamper {
            "schema" => last["payload"]["schemaBytes"] = serde_json::json!(b"{}".to_vec()),
            "inventory" => last["payload"]["inventoryBytes"] = serde_json::json!(b"{}".to_vec()),
            "root" => last["payload"]["record"]["trustedPluginRoot"] = serde_json::json!("{}"),
            "signature" => {
                last["payload"]["record"]["originalReceipt"]["signature"] =
                    serde_json::json!("invalid")
            }
            _ => unreachable!(),
        }
        // A valid local snapshot checksum cannot substitute for publisher provenance.
        last["payloadSha256"] =
            serde_json::json!(sha256(&canonical_bytes(&last["payload"]).unwrap()));
        let mut bytes = canonical_bytes(&last).unwrap();
        bytes.push(b'\n');
        fs::OpenOptions::new()
            .append(true)
            .open(&log)
            .unwrap()
            .write_all(&bytes)
            .unwrap();
        assert!(
            installer
                .retained_package_uninstall("fixture-engineering", &trust)
                .is_err(),
            "{tamper}"
        );
        assert!(installer.package_records().unwrap().is_empty());
    }
}

fn rewind_uninstall_log(path: &std::path::Path, phase: &str) {
    let content = fs::read_to_string(path).unwrap();
    let mut prefix = String::new();
    for line in content.lines() {
        prefix.push_str(line);
        prefix.push('\n');
        let snapshot: serde_json::Value = serde_json::from_str(line).unwrap();
        if snapshot["payload"]["phase"] == phase {
            fs::write(path, prefix).unwrap();
            return;
        }
    }
    panic!("phase {phase} was never durably written");
}

fn remove_last_installation_snapshot(root: &std::path::Path) {
    let path = root.join("installations.jsonl");
    let content = fs::read_to_string(&path).unwrap();
    let lines: Vec<_> = content.lines().collect();
    assert!(lines.len() > 1);
    fs::write(path, format!("{}\n", lines[..lines.len() - 1].join("\n"))).unwrap();
}

#[test]
fn generic_uninstall_retries_delete_store_and_terminal_append_crash_windows() {
    use transaction_host::installer::PackageUninstallPhase;
    for window in ["partialTree", "afterDelete", "beforeStore", "afterStore"] {
        let (root, installer, trust, record) = installed_package_for_uninstall();
        let operation = uuid::Uuid::new_v4();
        installer
            .prepare_package_uninstall("fixture-engineering", 2, operation, &trust)
            .unwrap();
        let committed = installer
            .commit_package_uninstall(operation, 2, &trust)
            .unwrap();
        assert_eq!(committed.phase(), PackageUninstallPhase::Uninstalled);
        let log = root
            .path()
            .join("journals")
            .join(format!("{operation}.jsonl"));
        let phase = if matches!(window, "partialTree" | "afterDelete") {
            "removingAssets"
        } else {
            "assetsRemoved"
        };
        rewind_uninstall_log(&log, phase);
        if window != "afterStore" {
            remove_last_installation_snapshot(root.path());
        }
        let destination = installer.package_path(&record.release).unwrap();
        if window == "partialTree" {
            fs::create_dir(&destination).unwrap();
            fs::write(
                destination.join("README.md"),
                b"Synthetic transaction fixture",
            )
            .unwrap();
        }
        drop(installer);
        let reopened = Installer::open(root.path()).unwrap();
        let journal_before = fs::read(&log).unwrap();
        let store_before = fs::read(root.path().join("installations.jsonl")).unwrap();
        reopened.recover().unwrap();
        assert_eq!(
            fs::read(&log).unwrap(),
            journal_before,
            "startup must not replay cleanup"
        );
        assert_eq!(
            fs::read(root.path().join("installations.jsonl")).unwrap(),
            store_before
        );
        assert_eq!(destination.exists(), window == "partialTree");
        let finished = reopened
            .commit_package_uninstall(operation, 2, &trust)
            .unwrap();
        assert_eq!(finished.phase(), PackageUninstallPhase::Uninstalled);
        assert_eq!(finished.expected_store_revision(), 3);
        assert!(reopened.package_records().unwrap().is_empty());
        assert!(!destination.exists());
        let log_before_retry = fs::read(&log).unwrap();
        reopened
            .commit_package_uninstall(operation, 3, &trust)
            .unwrap();
        assert_eq!(
            fs::read(&log).unwrap(),
            log_before_retry,
            "exact completed retry is read-only"
        );
        let retained = reopened
            .retained_package_uninstall("fixture-engineering", &trust)
            .unwrap()
            .unwrap();
        assert_eq!(retained.operation_id(), operation);
        assert_eq!(retained.record().archive_digest, record.archive_digest);
        assert_eq!(retained.configuration().revision, 0);
        assert!(reopened
            .find_recoverable_installation(
                "fixture-engineering",
                &record.release.plugin_version,
                &record.archive_digest
            )
            .unwrap()
            .is_none());
    }
}

#[test]
fn generic_uninstall_partial_delete_retry_preserves_unproven_new_files() {
    let (root, installer, trust, record) = installed_package_for_uninstall();
    let operation = uuid::Uuid::new_v4();
    installer
        .prepare_package_uninstall("fixture-engineering", 2, operation, &trust)
        .unwrap();
    installer
        .commit_package_uninstall(operation, 2, &trust)
        .unwrap();
    rewind_uninstall_log(
        &root
            .path()
            .join("journals")
            .join(format!("{operation}.jsonl")),
        "removingAssets",
    );
    remove_last_installation_snapshot(root.path());
    let destination = installer.package_path(&record.release).unwrap();
    fs::create_dir(&destination).unwrap();
    fs::write(
        destination.join("user-model.3dm"),
        b"not-in-signed-inventory",
    )
    .unwrap();
    assert!(
        installer
            .commit_package_uninstall(operation, 2, &trust)
            .is_err(),
        "resuming an authorized deletion cannot authorize subsequently added files"
    );
    assert_eq!(
        fs::read(destination.join("user-model.3dm")).unwrap(),
        b"not-in-signed-inventory"
    );
    assert_eq!(installer.package_records().unwrap().len(), 1);
}

#[test]
fn generic_uninstall_old_journal_cannot_delete_changed_configuration_or_same_version_reinstall() {
    use transaction_host::installer::PackageInstallOperationContext;
    for reinstall in [false, true] {
        let (_root, installer, trust, record) = installed_package_for_uninstall();
        let operation = uuid::Uuid::new_v4();
        installer
            .prepare_package_uninstall("fixture-engineering", 2, operation, &trust)
            .unwrap();
        if reinstall {
            let (verified, bytes, raw, _, _) =
                transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
            installer
                .install_package(
                    &verified,
                    &bytes,
                    &PackageInstallOperationContext {
                        cancelled: &AtomicBool::new(false),
                        operation_id: uuid::Uuid::new_v4(),
                        connector_id: &record.connector_instance_id,
                        expected_revision: 2,
                        accepted_at: 11,
                        trusted_plugin_root: &raw,
                        report_stage: |_| {},
                    },
                )
                .unwrap();
        } else {
            installer.save_configuration("fixture-engineering", 2, 0,
                &serde_json::json!({"type":"object","additionalProperties":false,"properties":{}}),
                serde_json::json!({})).unwrap();
        }
        assert_eq!(
            installer
                .commit_package_uninstall(operation, 2, &trust)
                .err(),
            Some(PluginError::RevisionConflict)
        );
        // Substituting today's revision cannot refresh an old journal's authority either.
        assert_eq!(
            installer
                .commit_package_uninstall(operation, 3, &trust)
                .err(),
            Some(PluginError::RevisionConflict)
        );
        assert!(installer.package_path(&record.release).unwrap().is_dir());
        assert_eq!(installer.package_records().unwrap().len(), 1);
    }
}

#[cfg(windows)]
#[test]
fn generic_uninstall_rejects_reparse_tree_and_preserves_external_content() {
    let (_root, installer, trust, record) = installed_package_for_uninstall();
    let external = tempfile::tempdir().unwrap();
    fs::write(
        external.path().join("keep.txt"),
        b"external-test-owned-content",
    )
    .unwrap();
    let operation = uuid::Uuid::new_v4();
    installer
        .prepare_package_uninstall("fixture-engineering", 2, operation, &trust)
        .unwrap();
    let destination = installer.package_path(&record.release).unwrap();
    let link = destination.join("unowned-junction");
    let output = std::process::Command::new("powershell.exe")
        .args(["-NoProfile", "-NonInteractive", "-Command", "New-Item -ItemType Junction -Path $env:UNINSTALL_TEST_LINK -Target $env:UNINSTALL_TEST_TARGET -ErrorAction Stop | Out-Null"])
        .env("UNINSTALL_TEST_LINK", &link)
        .env("UNINSTALL_TEST_TARGET", external.path())
        .output().unwrap();
    assert!(
        output.status.success(),
        "temporary junction fixture creation failed"
    );
    let result = installer.commit_package_uninstall(operation, 2, &trust);
    // Remove only the junction itself before TempDir's cleanup.
    fs::remove_dir(&link).unwrap();
    assert!(result.is_err());
    assert_eq!(
        fs::read(external.path().join("keep.txt")).unwrap(),
        b"external-test-owned-content"
    );
    assert!(destination.is_dir());
    assert_eq!(installer.package_records().unwrap().len(), 1);
}

#[test]
fn staged_package_install_waits_for_commit_without_changing_installed_truth() {
    use transaction_host::installer::PackageInstallOperationContext;
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, raw, _, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.1.0");
    let cancelled = AtomicBool::new(false);
    let operation = uuid::Uuid::new_v4();
    let connector = format!("ci_{}", "8".repeat(32));
    let prepared = installer
        .stage_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &cancelled,
                operation_id: operation,
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &raw,
                report_stage: |_| {},
            },
        )
        .unwrap();
    assert!(
        installer.package_records().unwrap().is_empty(),
        "stage must not commit installed truth"
    );
    assert_eq!(installer.records().unwrap().revision, 1);
    assert!(!installer
        .package_path(verified.manifest())
        .unwrap()
        .exists());
    assert!(root
        .path()
        .join("staging")
        .join(operation.to_string())
        .is_dir());
    let committed = installer
        .commit_staged_package(prepared, &cancelled, |_| {})
        .unwrap();
    assert_eq!(committed.connector_instance_id, connector);
    assert_eq!(installer.records().unwrap().revision, 2);
    assert!(installer
        .package_path(verified.manifest())
        .unwrap()
        .is_dir());
}

#[test]
fn staged_package_install_rechecks_store_assets_and_cancellation() {
    use transaction_host::installer::PackageInstallOperationContext;
    for change in ["store", "staged", "archive", "cancel", "discard"] {
        let (root, installer, _, old) = installed_package_for_uninstall();
        let (verified, bytes, raw, _, _) =
            transactions::signed_package(false, false, "fixture-engineering", false, "0.2.0");
        let cancelled = AtomicBool::new(false);
        let operation = uuid::Uuid::new_v4();
        let prepared = installer
            .stage_package(
                &verified,
                &bytes,
                &PackageInstallOperationContext {
                    cancelled: &cancelled,
                    operation_id: operation,
                    connector_id: &old.connector_instance_id,
                    expected_revision: 2,
                    accepted_at: 11,
                    trusted_plugin_root: &raw,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let staging = root.path().join("staging").join(operation.to_string());
        let archive = root.path().join("staging").join(format!("{operation}.zip"));
        let foreign = root.path().join("staging").join("foreign-user-file.txt");
        fs::write(&foreign, b"keep").unwrap();
        let old_path = installer.package_path(&old.release).unwrap();
        match change {
            "store" => {
                installer.save_configuration("fixture-engineering", 2, 0,
                    &serde_json::json!({"type":"object","additionalProperties":false,"properties":{}}),
                    serde_json::json!({})).unwrap();
            }
            "staged" => fs::write(staging.join("README.md"), b"changed").unwrap(),
            "archive" => fs::write(&archive, b"changed").unwrap(),
            "cancel" => cancelled.store(true, std::sync::atomic::Ordering::Release),
            "discard" => {}
            _ => unreachable!(),
        }
        let before = fs::read(root.path().join("installations.jsonl")).unwrap();
        if change == "discard" {
            installer.discard_prepared_package(prepared).unwrap();
        } else {
            let error = installer
                .commit_staged_package(prepared, &cancelled, |_| {})
                .err();
            assert!(error.is_some(), "{change}");
            if change == "store" {
                assert_eq!(error, Some(PluginError::RevisionConflict));
            }
            if change == "cancel" {
                assert_eq!(error, Some(PluginError::OperationCancelled));
            }
        }
        assert!(!staging.exists(), "{change}");
        assert!(!archive.exists(), "{change}");
        assert_eq!(fs::read(&foreign).unwrap(), b"keep");
        assert_eq!(
            fs::read(root.path().join("installations.jsonl")).unwrap(),
            before
        );
        assert!(old_path.is_dir());
        assert!(!installer
            .package_path(verified.manifest())
            .unwrap()
            .exists());
        assert_eq!(
            installer.package_records().unwrap()[0].archive_digest,
            old.archive_digest
        );
        drop(installer);
        Installer::open(root.path()).unwrap().recover().unwrap();
    }
}

#[test]
fn staged_package_install_keeps_failed_publication_recoverable() {
    use transaction_host::installer::{InstallProgressStage, PackageInstallOperationContext};
    let (root, installer, _, old) = installed_package_for_uninstall();
    let (verified, bytes, raw, _, _) =
        transactions::signed_package(false, false, "fixture-engineering", false, "0.2.0");
    let cancelled = AtomicBool::new(false);
    let operation = uuid::Uuid::new_v4();
    let destination = installer.package_path(verified.manifest()).unwrap();
    let old_path = installer.package_path(&old.release).unwrap();
    let before = fs::read(root.path().join("installations.jsonl")).unwrap();
    let sentinel = root.path().join("staging").join("unrelated-user-file.txt");
    fs::write(&sentinel, b"preserve unrelated content").unwrap();
    let prepared = installer
        .stage_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &cancelled,
                operation_id: operation,
                connector_id: &old.connector_instance_id,
                expected_revision: 2,
                accepted_at: 11,
                trusted_plugin_root: &raw,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let result = installer.commit_staged_package(prepared, &cancelled, |stage| {
        if stage == InstallProgressStage::Publishing {
            // Model a publication that created its destination but did not finish copying.
            fs::create_dir(&destination).unwrap();
            fs::copy(
                root.path()
                    .join("staging")
                    .join(operation.to_string())
                    .join("README.md"),
                destination.join("README.md"),
            )
            .unwrap();
        }
    });
    assert!(result.is_err());
    assert!(destination.is_dir());
    let log = root
        .path()
        .join("journals")
        .join(format!("{operation}.jsonl"));
    let content = fs::read_to_string(&log).unwrap();
    let last: serde_json::Value = serde_json::from_str(content.lines().last().unwrap()).unwrap();
    assert_eq!(
        last["payload"]["phase"], "publishing",
        "a residual publication must remain eligible for existing recovery"
    );
    assert_eq!(
        fs::read(root.path().join("installations.jsonl")).unwrap(),
        before
    );
    assert!(old_path.is_dir());
    drop(installer);
    let reopened = Installer::open(root.path()).unwrap();
    reopened.recover().unwrap();
    assert!(!destination.exists());
    assert_eq!(fs::read(&sentinel).unwrap(), b"preserve unrelated content");
    assert!(old_path.is_dir());
    assert_eq!(
        reopened.package_records().unwrap()[0].archive_digest,
        old.archive_digest
    );
    assert_eq!(
        fs::read(root.path().join("installations.jsonl")).unwrap(),
        before
    );
}

#[test]
fn uninstall_settlement_accepts_owned_secret_epoch_and_requires_exact_effective_revision() {
    use std::sync::{Arc, Mutex};
    use transaction_host::{
        agent_contract_validation::decode_private_control,
        installer::PackageInstallOperationContext,
        secrets::{CredentialValue, PluginSecretStore, SecretStore},
    };
    #[derive(Default)]
    struct MemoryCredential(Mutex<Option<Vec<u8>>>);
    impl PluginSecretStore for MemoryCredential {
        fn read_target(&self, target: &str) -> Result<Option<CredentialValue>, PluginError> {
            self.read(target)
        }
        fn write_target(&self, target: &str, value: &CredentialValue) -> Result<(), PluginError> {
            self.write(target, value)
        }
        fn delete_target(&self, target: &str) -> Result<(), PluginError> {
            self.delete(target)
        }
    }
    impl MemoryCredential {
        fn read(&self, _: &str) -> Result<Option<CredentialValue>, PluginError> {
            self.0
                .lock()
                .unwrap()
                .clone()
                .map(CredentialValue::new)
                .transpose()
        }
        fn write(&self, _: &str, value: &CredentialValue) -> Result<(), PluginError> {
            *self.0.lock().unwrap() = Some(value.expose().to_vec());
            Ok(())
        }
        fn delete(&self, _: &str) -> Result<(), PluginError> {
            *self.0.lock().unwrap() = None;
            Ok(())
        }
    }

    for delete in [false, true] {
        let root = tempfile::tempdir().unwrap();
        let installer = Arc::new(Installer::open(root.path()).unwrap());
        let (verified, bytes, raw, trust, _) =
            transactions::signed_package(false, false, "fixture-engineering", true, "0.1.0");
        let record = installer
            .install_package(
                &verified,
                &bytes,
                &PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "9".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &raw,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let schema =
            serde_json::json!({"type":"object","additionalProperties":false,"properties":{}});
        installer
            .save_configuration("fixture-engineering", 2, 0, &schema, serde_json::json!({}))
            .unwrap();
        let resource = serde_json::json!({
            "identity":{"sourceIdentity":"github:XIAOYUGAN666/opendesign-plugins","packageId":"fixture-engineering"},
            "pluginVersion":"0.1.0", "artifactVariantId":record.release.artifact_variant_id,
            "connectorBuildId":record.release.connector_build_id,"toolCatalogDigest":record.release.tool_catalog_digest,
            "configurationRevision":1,"resourceRevision":1,"secretRevision":0});
        let controls = |operation: uuid::Uuid, action: &str, resource: serde_json::Value| {
            let request = serde_json::json!({"operationId":operation.to_string(),"action":action,
                "expectedRevision":installer.records().unwrap().revision,"resource":resource});
            let decision = serde_json::json!({"operationId":request["operationId"],"resource":resource,
                "revision":request["expectedRevision"],"status":"granted","threadIds":[]});
            (request, decision)
        };
        let service = SecretStore::new(installer.clone(), Arc::new(MemoryCredential::default()));
        let (request, decision) = controls(uuid::Uuid::new_v4(), "configure", resource.clone());
        service
            .set_slot_with_decision(
                "fixture-engineering",
                "dlubal-api-key",
                0,
                &decode_private_control(&serde_json::to_vec(&request).unwrap()).unwrap(),
                &decode_private_control(&serde_json::to_vec(&decision).unwrap()).unwrap(),
                CredentialValue::new(b"first-fixture-key".to_vec()).unwrap(),
            )
            .unwrap();
        let mut owned = resource.clone();
        owned["secretRevision"] = serde_json::json!(1);
        let (request, decision) = controls(uuid::Uuid::new_v4(), "configure", owned.clone());
        let mut completion = request.clone();
        completion["observed"] = serde_json::json!("completed");
        installer
            .acknowledge_configuration(
                &decode_private_control(&serde_json::to_vec(&request).unwrap()).unwrap(),
                &decode_private_control(&serde_json::to_vec(&decision).unwrap()).unwrap(),
                &decode_private_control(&serde_json::to_vec(&completion).unwrap()).unwrap(),
            )
            .unwrap();
        let (request, decision) = controls(uuid::Uuid::new_v4(), "configure", owned.clone());
        let request = decode_private_control(&serde_json::to_vec(&request).unwrap()).unwrap();
        let decision = decode_private_control(&serde_json::to_vec(&decision).unwrap()).unwrap();
        if delete {
            service
                .delete_slot_with_decision(
                    "fixture-engineering",
                    "dlubal-api-key",
                    1,
                    &request,
                    &decision,
                )
                .unwrap();
        } else {
            service
                .set_slot_with_decision(
                    "fixture-engineering",
                    "dlubal-api-key",
                    1,
                    &request,
                    &decision,
                    CredentialValue::new(b"replacement-fixture-key".to_vec()).unwrap(),
                )
                .unwrap();
        }
        installer
            .save_configuration(
                "fixture-engineering",
                installer.records().unwrap().revision,
                1,
                &schema,
                serde_json::json!({}),
            )
            .unwrap();
        let operation = uuid::Uuid::new_v4();
        let prepared = installer
            .prepare_package_uninstall(
                "fixture-engineering",
                installer.records().unwrap().revision,
                operation,
                &trust,
            )
            .unwrap();
        assert_eq!(prepared.configuration().revision, 2);
        assert_eq!(prepared.configuration().effective_resource_revision, 1);
        assert_eq!(
            prepared
                .configuration()
                .credential_bundle_revision()
                .unwrap(),
            2
        );
        installer
            .commit_package_uninstall(operation, prepared.expected_store_revision(), &trust)
            .unwrap();
        // First prove the real owned descriptor can settle after a newer desired Key mutation.
        let (request, decision) = controls(operation, "uninstall", owned.clone());
        let acknowledged = installer.acknowledge_package_uninstall(
            operation,
            &decode_private_control(&serde_json::to_vec(&request).unwrap()).unwrap(),
            &decode_private_control(&serde_json::to_vec(&decision).unwrap()).unwrap(),
            &trust,
        );
        assert!(
            acknowledged.is_ok(),
            "old owned Key epoch must settle: {:?}",
            acknowledged.err()
        );
        for (field, value) in [
            ("secretRevision", 3),
            ("resourceRevision", 0),
            ("resourceRevision", 2),
            ("configurationRevision", 3),
        ] {
            let mut invalid = owned.clone();
            invalid[field] = serde_json::json!(value);
            let (request, decision) = controls(operation, "uninstall", invalid);
            assert_eq!(
                installer
                    .acknowledge_package_uninstall(
                        operation,
                        &decode_private_control(&serde_json::to_vec(&request).unwrap()).unwrap(),
                        &decode_private_control(&serde_json::to_vec(&decision).unwrap()).unwrap(),
                        &trust
                    )
                    .err(),
                Some(PluginError::AttachmentRejected),
                "{field}={value}"
            );
        }
    }
}
