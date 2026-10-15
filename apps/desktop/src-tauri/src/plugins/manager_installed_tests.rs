// Included inside generic_package_transaction_tests: real installed candidate,
// test-only trust/software/Yak/control-pipe evidence, never a real Rhino session.

// Deterministic evidence-policy fixture, not a running or authenticated Provider.
// The package/schema pass the real signed installer; a compatible software
// observation and frozen resource are supplied at this private unit boundary.
fn managed_connection_policy_fixture(
    secret: Option<bool>,
) -> (
    tempfile::TempDir,
    Arc<PluginManager>,
    super::super::host::installer::InstallationRecordV2,
    OwnedManagedResource,
) {
    let package_id = if secret == Some(true) {
        "dlubal-rfem"
    } else {
        "fixture-engineering"
    };
    let mut schema = serde_json::json!({"type":"object","additionalProperties":false,
        "properties":{"units":{"type":"string"}}});
    let slots = if let Some(required) = secret {
        schema["properties"]["dlubal-api-key"] = serde_json::json!({
            "type":"string","format":"password","writeOnly":true});
        if required {
            schema["required"] = serde_json::json!(["dlubal-api-key"]);
        }
        vec![super::super::host::types::SecretSlotV1 {
            field_id: "dlubal-api-key".into(),
            component_id: package_id.into(),
        }]
    } else {
        vec![]
    };
    let (verified, bytes, root, _, receipt) =
        super::generic_transaction_fixtures::signed_package_with_configuration_and_slots(
            false,
            false,
            package_id,
            false,
            "0.1.0",
            Some(serde_json::to_vec(&schema).unwrap()),
            Some(slots),
        );
    let key = SigningKey::from_bytes(&[9; 32]);
    let trust = PublisherTrust::with_scopes(
        [("fixture".into(), key.verifying_key().to_bytes())],
        [(
            "fixture".into(),
            PublisherScope {
                repository_identity: OFFICIAL_REPOSITORY.into(),
                release_packages: BTreeSet::from([package_id.into()]),
                marketplace_packages: BTreeSet::from([package_id.into()]),
            },
        )],
    );
    let directory = tempfile::tempdir().unwrap();
    let mut market = MarketplaceClient::open(directory.path(), trust).unwrap();
    market
        .refresh_tree(
            &OfficialSourceV1::approved(),
            &"1".repeat(40),
            market_files(receipt, &bytes, 1, vec![]),
            10,
        )
        .unwrap();
    let manager = PluginManager::open_with_market(directory.path(), market).unwrap();
    manager
        .installer
        .install_package(
            &verified,
            &bytes,
            &super::super::host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "5".repeat(32)),
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let manifest = super::super::host::manifest::parse_plugin_manifest(&root).unwrap();
    let rules = super::super::host::manifest::derive_configuration_rules(
        &schema,
        &manifest.native.as_ref().unwrap().secret_slots,
    )
    .unwrap();
    manager
        .installer
        .save_configuration(
            package_id,
            2,
            0,
            &rules.ordinary_schema,
            serde_json::json!({"units":"mm"}),
        )
        .unwrap();
    let mut record = manager.installer.package_records().unwrap().remove(0);
    let software = SoftwareIdentityV1 {
        safe_identity: format!("si_{}", "a".repeat(32)),
        display_name: "Unit software evidence".into(),
        product: record.release.software.product.clone(),
        exact_build: record.release.software.supported_builds[0].clone(),
        architecture: record.release.platform.architecture.clone(),
        compatibility: Compatibility::Compatible,
    };
    record.software_identity = Some(software.clone());
    let mut descriptor = manager.installed_resource(&record).unwrap();
    descriptor["connectorInstanceId"] = serde_json::json!(record.connector_instance_id);
    descriptor["generation"] = serde_json::json!(1);
    descriptor["resourceRevision"] = serde_json::json!(1);
    descriptor["secretRevision"] = serde_json::json!(if secret == Some(true) { 1 } else { 0 });
    descriptor["url"] = serde_json::json!("http://127.0.0.1:8765/mcp");
    descriptor["bearerToken"] = serde_json::json!("unit-evidence-only-not-a-provider-credential");
    descriptor["softwareIdentity"] = serde_json::json!(software.safe_identity);
    descriptor["ordinaryConfiguration"] = serde_json::json!({"units":"mm"});
    descriptor["connectionState"] = serde_json::json!("unverified");
    let owned = OwnedManagedResource {
        process: Mutex::new(None),
        descriptor: super::super::host::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&descriptor).unwrap(),
        )
        .unwrap(),
        verified: StdMutex::new(None),
        attached_revision: AtomicU64::new(0),
        terminal: StdMutex::new(None),
        retired: StdMutex::new(vec![]),
        native_lease_generation: None,
    };
    (directory, manager, record, owned)
}

#[test]
fn managed_configuration_reuse_accepts_the_same_frozen_resource_and_software() {
    let (_directory, manager, record, owned) = managed_connection_policy_fixture(None);
    let mut current = manager
        .installer
        .configuration(&record.release.package_id)
        .unwrap();
    // Pure reuse-policy boundary: model a committed R1. No process or admission
    // is manufactured, and these facts are not written to the installation.
    current.effective_resource_revision = 1;
    let descriptor = serde_json::to_value(&owned.descriptor).unwrap();
    assert!(PluginManager::can_reuse_managed_configuration(
        &descriptor,
        &current,
        None,
        None,
        record.software_identity.as_ref(),
    )
    .unwrap());
}

#[test]
fn managed_configuration_reuse_rejects_an_uncommitted_resource_revision() {
    let (_directory, manager, record, owned) = managed_connection_policy_fixture(None);
    let current = manager
        .installer
        .configuration(&record.release.package_id)
        .unwrap();
    assert_eq!(current.revision, 1);
    assert_eq!(current.effective_resource_revision, 0);
    let descriptor = serde_json::to_value(&owned.descriptor).unwrap();
    assert_eq!(descriptor["configurationRevision"], 1);
    assert_eq!(descriptor["resourceRevision"], 1);
    assert!(
        !PluginManager::can_reuse_managed_configuration(
            &descriptor,
            &current,
            None,
            None,
            record.software_identity.as_ref(),
        )
        .unwrap(),
        "matching ordinary settings cannot commit or relabel a different resource revision"
    );
}

#[test]
fn managed_configuration_reuse_rejects_a_changed_detected_software_identity() {
    let (_directory, manager, record, owned) = managed_connection_policy_fixture(None);
    let mut current = manager
        .installer
        .configuration(&record.release.package_id)
        .unwrap();
    current.effective_resource_revision = 1;
    let descriptor = serde_json::to_value(&owned.descriptor).unwrap();
    let mut replacement = record.software_identity.unwrap();
    replacement.safe_identity = format!("si_{}", "b".repeat(32));
    assert!(
        !PluginManager::can_reuse_managed_configuration(
            &descriptor,
            &current,
            None,
            None,
            Some(&replacement),
        )
        .unwrap(),
        "a newly detected software installation cannot inherit the old process binding"
    );
}

#[test]
fn managed_configuration_reuse_uses_only_the_typed_empty_default_for_absent_ordinary_values() {
    let (_directory, manager, record, owned) = managed_connection_policy_fixture(None);
    let mut current = manager
        .installer
        .configuration(&record.release.package_id)
        .unwrap();
    current.effective_resource_revision = 1;
    current.values = serde_json::json!({});
    let mut descriptor = serde_json::to_value(&owned.descriptor).unwrap();
    descriptor
        .as_object_mut()
        .unwrap()
        .remove("ordinaryConfiguration");
    assert!(
        PluginManager::can_reuse_managed_configuration(&descriptor, &current, None, None, None,)
            .unwrap(),
        "typify may omit the owner-declared empty ordinary default"
    );
    descriptor["ordinaryConfiguration"] = serde_json::Value::Null;
    assert!(
        !PluginManager::can_reuse_managed_configuration(&descriptor, &current, None, None, None,)
            .unwrap(),
        "explicit null is not the typed default object"
    );
    descriptor
        .as_object_mut()
        .unwrap()
        .remove("ordinaryConfiguration");
    current.values = serde_json::json!({"units":"mm"});
    assert!(
        !PluginManager::can_reuse_managed_configuration(&descriptor, &current, None, None, None,)
            .unwrap(),
        "an omitted empty default cannot match nonempty ordinary values"
    );
}

#[tokio::test]
async fn generic_managed_readiness_is_withdrawn_when_renewal_fails() {
    let mut fixture = ReplacementFixture::new().await;
    fixture.finish().await.unwrap();
    let before = fixture.manager.get("fixture-engineering").unwrap();
    let agent = fixture.manager.agent.read().await.clone().unwrap();
    let revision = fixture.manager.published_revision.load(Ordering::Acquire);
    fixture.server.abort();
    tokio::task::yield_now().await;
    let renewed = fixture
        .manager
        .renew_published_snapshot(&agent, revision)
        .await;
    let after = fixture.manager.get("fixture-engineering").unwrap();
    fixture.cleanup().await;
    assert!(before.mcp_ready && before.engineering_ready);
    assert!(renewed.is_err());
    assert!(!after.mcp_ready && !after.engineering_ready);
}

#[tokio::test]
async fn generic_managed_readiness_rejects_disabled_dead_or_uncommitted_resources() {
    let mut observations = Vec::new();
    for case in ["disabled", "dead", "resource"] {
        let mut fixture = ReplacementFixture::new().await;
        fixture.finish().await.unwrap();
        let before = fixture.manager.get("fixture-engineering").unwrap();
        let record = fixture
            .manager
            .installer
            .package_records()
            .unwrap()
            .remove(0);
        let owned = fixture
            .manager
            .owned_managed
            .lock()
            .unwrap()
            .get(&record.connector_instance_id)
            .cloned()
            .unwrap();
        if case == "disabled" {
            fixture
                .manager
                .installer
                .set_package_enabled(
                    "fixture-engineering",
                    fixture.manager.installer.records().unwrap().revision,
                    false,
                    fixture.manager.market.trust(),
                )
                .unwrap();
            fixture.manager.publish_snapshot().await.unwrap();
            let agent = fixture.manager.agent.read().await.clone().unwrap();
            let revision = fixture.manager.published_revision.load(Ordering::Acquire);
            fixture
                .manager
                .renew_published_snapshot(&agent, revision)
                .await
                .unwrap();
        } else if case == "dead" {
            let process = owned.process.lock().await.take().unwrap();
            let (view, _) = process.execution_observation().unwrap();
            process
                .stop(std::time::Duration::from_secs(3))
                .await
                .unwrap();
            *owned.terminal.lock().unwrap() = Some(TerminalResource {
                descriptor: owned.descriptor.clone(),
                view,
                operation_id: uuid::Uuid::new_v4(),
            });
        } else {
            fixture
                .manager
                .installer
                .mutate_configuration(
                    "fixture-engineering",
                    fixture.manager.installer.records().unwrap().revision,
                    2,
                    |configuration, persist| {
                        configuration.effective_resource_revision = 1;
                        persist(configuration)
                    },
                )
                .unwrap();
        }
        let after = fixture.manager.get("fixture-engineering").unwrap();
        observations.push((
            case,
            before.mcp_ready && before.engineering_ready,
            after.mcp_ready || after.engineering_ready,
        ));
        fixture.cleanup().await;
    }
    for (case, before, after) in observations {
        assert!(before, "{case}: valid baseline must be ready");
        assert!(
            !after,
            "{case}: the changed owner facts must withdraw readiness"
        );
    }
}

#[tokio::test]
async fn generic_managed_attachment_rejects_duplicate_ack_ids_before_applying_any() {
    use super::super::host::agent_connection::{ConnectorStatus, RegistryStatus};
    let mut fixture = ReplacementFixture::new().await;
    fixture.finish().await.unwrap();
    let owned = fixture
        .manager
        .owned_managed
        .lock()
        .unwrap()
        .values()
        .next()
        .cloned()
        .unwrap();
    let extra_id = format!("ci_{}", "e".repeat(32));
    let mut extra = serde_json::to_value(&owned.descriptor).unwrap();
    extra["connectorInstanceId"] = serde_json::json!(extra_id);
    // Additional ACK-policy owner only: no process, engineering evidence or
    // claim of actual admission. Its presence reproduces duplicate A replacing B.
    fixture.manager.owned_managed.lock().unwrap().insert(
        extra_id,
        Arc::new(OwnedManagedResource {
            process: Mutex::new(None),
            descriptor: super::super::host::agent_contract_validation::decode_private_control(
                &serde_json::to_vec(&extra).unwrap(),
            )
            .unwrap(),
            verified: StdMutex::new(None),
            attached_revision: AtomicU64::new(0),
            terminal: StdMutex::new(None),
            retired: StdMutex::new(vec![]),
            native_lease_generation: None,
        }),
    );
    let connector = ConnectorStatus {
        connector_instance_id: owned.descriptor.connector_instance_id.to_string(),
        generation: owned.descriptor.generation.get(),
        status: "attached".into(),
        in_flight: 0,
    };
    let revision = fixture.manager.published_revision.load(Ordering::Acquire);
    let applied = fixture.manager.apply_agent_status(
        RegistryStatus {
            schema_version: 1,
            host_generation: Some(fixture.manager.host_generation.clone()),
            revision,
            lease_active: true,
            connectors: vec![connector.clone(), connector],
        },
        revision,
    );
    let view = fixture.manager.get("fixture-engineering").unwrap();
    fixture.cleanup().await;
    assert!(matches!(applied, Err(PluginError::AttachmentRejected)));
    assert!(!view.mcp_ready && !view.engineering_ready);
}

#[test]
fn managed_connection_verifies_generic_without_a_required_secret() {
    let (_directory, manager, record, owned) = managed_connection_policy_fixture(None);
    assert!(manager
        .managed_connection_verified(&record, &owned)
        .unwrap());
    let mut incompatible = record.clone();
    incompatible
        .software_identity
        .as_mut()
        .unwrap()
        .compatibility = Compatibility::UnsupportedBuild;
    assert!(!manager
        .managed_connection_verified(&incompatible, &owned)
        .unwrap());
}

#[test]
fn managed_connection_optional_unconfigured_secret_does_not_block_connection() {
    let (_directory, manager, record, owned) = managed_connection_policy_fixture(Some(false));
    assert!(manager
        .installer
        .configuration(&record.release.package_id)
        .unwrap()
        .slots
        .is_empty());
    assert!(manager
        .managed_connection_verified(&record, &owned)
        .unwrap());
}

#[test]
fn managed_connection_required_secret_proof_survives_ordinary_edits_but_not_key_changes() {
    let (_directory, manager, record, owned) = managed_connection_policy_fixture(Some(true));
    let package = record.release.package_id.as_str();
    assert!(!manager
        .managed_connection_verified(&record, &owned)
        .unwrap());
    manager
        .installer
        .mutate_configuration(
            package,
            manager.installer.records().unwrap().revision,
            1,
            |configuration, persist| {
                configuration
                    .slots
                    .push(super::super::host::secrets::CredentialSlotRecord {
                        field_id: "dlubal-api-key".into(),
                        reference: super::super::host::secrets::CredentialReference::OwnedConnector(
                            record.connector_instance_id.clone(),
                        ),
                        owned_package_id: Some(package.into()),
                        revision: 1,
                        pending_revision: None,
                        verified_revision: None,
                        verified_resource_revision: None,
                        observed_presence: Some(true),
                    });
                persist(configuration)
            },
        )
        .unwrap();
    assert!(
        !manager
            .managed_connection_verified(&record, &owned)
            .unwrap(),
        "presence alone is not authentication"
    );
    *owned.verified.lock().unwrap() = Some(VerifiedConnection {
        generation: 1,
        configuration_revision: 1,
        resource_revision: 1,
        secret_revision: 1,
    });
    assert!(manager
        .managed_connection_verified(&record, &owned)
        .unwrap());
    let manifest =
        super::super::host::manifest::parse_plugin_manifest(record.trusted_plugin_root.as_bytes())
            .unwrap();
    let schema = serde_json::from_slice(
        &manager
            .installer
            .package_file(&record, "configuration.schema.json", 65536)
            .unwrap(),
    )
    .unwrap();
    let rules = super::super::host::manifest::derive_configuration_rules(
        &schema,
        &manifest.native.as_ref().unwrap().secret_slots,
    )
    .unwrap();
    manager
        .installer
        .save_configuration(
            package,
            manager.installer.records().unwrap().revision,
            1,
            &rules.ordinary_schema,
            serde_json::json!({"units":"m"}),
        )
        .unwrap();
    assert_eq!(
        manager.installer.configuration(package).unwrap().revision,
        2
    );
    assert!(
        manager
            .managed_connection_verified(&record, &owned)
            .unwrap(),
        "desired ordinary edit preserves old frozen resource evidence"
    );
    manager
        .installer
        .mutate_configuration(
            package,
            manager.installer.records().unwrap().revision,
            2,
            |configuration, persist| {
                configuration.slots[0].revision = 2;
                persist(configuration)
            },
        )
        .unwrap();
    assert!(
        !manager
            .managed_connection_verified(&record, &owned)
            .unwrap(),
        "changed credential bundle invalidates old proof"
    );
}

#[test]
fn verified_connection_is_bound_to_the_frozen_resource_not_desired_configuration() {
    let proof = VerifiedConnection {
        generation: 2,
        configuration_revision: 3,
        resource_revision: 3,
        secret_revision: 4,
    };
    let descriptor = serde_json::json!({"generation":2,"configurationRevision":3,
        "resourceRevision":3,"secretRevision":4});
    assert!(proof.matches_descriptor(&descriptor));
    for field in [
        "generation",
        "configurationRevision",
        "resourceRevision",
        "secretRevision",
    ] {
        let mut different = descriptor.clone();
        different[field] = serde_json::json!(9);
        assert!(!proof.matches_descriptor(&different), "{field}");
    }
    // Saving a desired revision does not rewrite the original owner's proof.
    assert!(proof.matches_descriptor(&descriptor));
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn configure_agent_replacement_waits_for_the_snapshot_publication_owner() {
    let (_directory, manager, _, _, _) = setup(false);
    let (mut child, stdin, endpoint) =
        super::process_test_fixture::live_control_agent_endpoint(&manager).await;
    manager
        .reconciliation_started
        .store(true, Ordering::Release);
    manager
        .rhino_listener_started
        .store(true, Ordering::Release);
    let old = manager.agent.read().await.clone().unwrap();
    let next_revision = manager.agent_revision.load(Ordering::Acquire) + 1;
    manager.published_revision.store(7, Ordering::Release);
    let writer = manager.snapshot_publish.lock().await;
    let entered = Arc::new(tokio::sync::Notify::new());
    let waiting = entered.notified();
    let replacement = tokio::spawn({
        let manager = manager.clone();
        let entered = entered.clone();
        async move {
            entered.notify_one();
            manager
                .configure_agent(
                    AgentPluginClient::new(
                        &endpoint,
                        "host-live-control-fixture-0123456789abcdef".into(),
                    )
                    .unwrap(),
                    Arc::new(|_| {}),
                )
                .await;
        }
    });
    waiting.await;
    tokio::time::sleep(std::time::Duration::from_millis(50)).await;
    let previous_retained = manager
        .agent
        .read()
        .await
        .as_ref()
        .is_some_and(|current| Arc::ptr_eq(current, &old));
    let revision_retained = manager.published_revision.load(Ordering::Acquire) == 7;
    drop(writer);
    let completion = tokio::time::timeout(std::time::Duration::from_secs(20), replacement).await;
    let replaced = manager
        .agent
        .read()
        .await
        .as_ref()
        .is_some_and(|current| !Arc::ptr_eq(current, &old));
    let accepted_revision = manager.published_revision.load(Ordering::Acquire);
    drop(stdin);
    let stopped = tokio::time::timeout(std::time::Duration::from_secs(10), child.wait()).await;
    if stopped.is_err() {
        child.kill().await.unwrap();
        child.wait().await.unwrap();
    }
    assert!(
        previous_retained,
        "new Agent cannot replace the owner during an old publication"
    );
    assert!(
        revision_retained,
        "old publication revision must remain until its writer releases"
    );
    completion.unwrap().unwrap();
    assert!(replaced);
    assert_eq!(
        accepted_revision, next_revision,
        "fresh Agent must ACK its first publication without inheriting old revision"
    );
}

#[tokio::test]
async fn generic_managed_readiness_requires_the_exact_live_agent_attachment_ack() {
    use super::super::host::agent_connection::{ConnectorStatus, RegistryStatus};
    // Real controlled child process and signed fixture installation, with no
    // engineering secret. A typed control ACK is not real MCP/software proof.
    let mut fixture = ReplacementFixture::new().await;
    let finished = fixture.finish().await;
    if finished.is_err() {
        fixture.cleanup().await;
        panic!("the existing controlled resource replacement fixture must complete");
    }
    let descriptor = finished.unwrap();
    let connector = descriptor.connector_instance_id.to_string();
    let generation = descriptor.generation.get();
    let revision = fixture.manager.published_revision.load(Ordering::Acquire);
    let owner = fixture
        .manager
        .owned_managed
        .lock()
        .unwrap()
        .get(&connector)
        .cloned()
        .unwrap();
    let status = |attachment: &str, peer_generation: u64, lease_active: bool| RegistryStatus {
        schema_version: 1,
        host_generation: Some(fixture.manager.host_generation.clone()),
        revision,
        lease_active,
        connectors: vec![ConnectorStatus {
            connector_instance_id: connector.clone(),
            generation: peer_generation,
            status: attachment.into(),
            in_flight: 0,
        }],
    };
    let attached = fixture
        .manager
        .apply_agent_status(status("attached", generation, true), revision);
    let ready = fixture.manager.get("fixture-engineering").unwrap();
    let waiting = fixture
        .manager
        .apply_agent_status(status("waitingAgent", generation, true), revision);
    let waiting_view = fixture.manager.get("fixture-engineering").unwrap();
    let waiting_owner_retained = fixture
        .manager
        .owned_managed
        .lock()
        .unwrap()
        .get(&connector)
        .is_some_and(|current| Arc::ptr_eq(current, &owner));
    let waiting_process_alive = {
        let mut process = owner.process.lock().await;
        process
            .as_mut()
            .is_some_and(|process| process.is_running().unwrap())
    };
    let detached = fixture
        .manager
        .apply_agent_status(status("detached", generation, true), revision);
    let detached_view = fixture.manager.get("fixture-engineering").unwrap();
    let restored_before_wrong_generation = fixture
        .manager
        .apply_agent_status(status("attached", generation, true), revision);
    let wrong_generation = fixture
        .manager
        .apply_agent_status(status("attached", generation + 1, true), revision);
    let wrong_generation_view = fixture.manager.get("fixture-engineering").unwrap();
    let restored_before_expired_lease = fixture
        .manager
        .apply_agent_status(status("attached", generation, true), revision);
    let expired_lease = fixture
        .manager
        .apply_agent_status(status("attached", generation, false), revision);
    let expired_view = fixture.manager.get("fixture-engineering").unwrap();
    fixture.cleanup().await;
    assert!(attached.is_ok());
    assert!(
        ready.mcp_ready && ready.engineering_ready,
        "a live current configured resource with an exact attached ACK must be ready"
    );
    assert!(waiting.is_ok());
    assert!(
        !waiting_view.mcp_ready && !waiting_view.engineering_ready,
        "waiting Agent metadata cannot retain attached readiness"
    );
    assert!(
        waiting_owner_retained && waiting_process_alive,
        "attachment loss does not prove the owned process may be released"
    );
    assert!(detached.is_ok());
    assert!(!detached_view.mcp_ready && !detached_view.engineering_ready);
    assert!(restored_before_wrong_generation.is_ok());
    assert!(matches!(
        wrong_generation,
        Err(PluginError::AttachmentRejected)
    ));
    assert!(
        !wrong_generation_view.mcp_ready && !wrong_generation_view.engineering_ready,
        "a wrong-generation control ACK cannot leave the resource ready"
    );
    assert!(restored_before_expired_lease.is_ok());
    assert!(matches!(
        expired_lease,
        Err(PluginError::AttachmentRejected)
    ));
    assert!(
        !expired_view.mcp_ready && !expired_view.engineering_ready,
        "an inactive Host control lease cannot leave the resource ready"
    );
}

#[cfg(windows)]
struct InstalledRhinoYakFixture(NativeYakFixture, String);

#[tokio::test]
async fn exited_managed_parent_keeps_unknown_owner_but_loses_connected_evidence() {
    let heartbeat = tempfile::tempdir().unwrap();
    let fixture = ReplacementFixture::new_with_native_source(false, Some(heartbeat.path())).await;
    fixture.maintenance.finish("compensated").await.unwrap();
    let original = serde_json::to_value(&fixture.old.descriptor).unwrap();
    std::fs::write(
        heartbeat.path().join("exit-parent"),
        b"owned test fixture only",
    )
    .unwrap();
    tokio::time::timeout(std::time::Duration::from_secs(3), async {
        loop {
            if !fixture
                .old
                .process
                .lock()
                .await
                .as_mut()
                .unwrap()
                .is_running()
                .unwrap()
            {
                break;
            }
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
    })
    .await
    .unwrap();
    let published = fixture.manager.publish_snapshot().await;
    let last = fixture.captured.lock().unwrap().last().cloned().unwrap();
    let same_owner = fixture
        .manager
        .owned_managed
        .lock()
        .unwrap()
        .get(fixture.old.descriptor.connector_instance_id.as_str())
        .is_some_and(|owned| Arc::ptr_eq(owned, &fixture.old));
    let retained = serde_json::to_value(&fixture.old.descriptor).unwrap();
    fixture.cleanup().await;
    published.unwrap();
    assert_eq!(last["connectors"][0]["connectionState"], "unverified");
    assert_eq!(last["connectors"][0]["generation"], original["generation"]);
    assert!(
        same_owner,
        "process exit must not discard unknown execution ownership"
    );
    assert_eq!(retained, original);
}

#[cfg(windows)]
async fn installed_rhino_actual_metadata(descriptor: &serde_json::Value) -> serde_json::Value {
    use tokio::io::AsyncWriteExt;
    // This Agent-side test probe imports no Provider source. All declarations
    // come through the actual installed Provider's standard MCP endpoint.
    let script = r#"
import asyncio, json, sys
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from app.agent.plugin_runtime.connections import safe_http_client
from app.agent.plugin_runtime.discovery import canonical_digest, normalize_tools
async def main():
    value = json.loads(sys.stdin.buffer.readline(65537))
    transport = StreamableHttpTransport(value['url'], auth=value['bearerToken'], httpx_client_factory=safe_http_client)
    async with Client(transport) as client:
        tools = normalize_tools(await client.list_tools())
    print(json.dumps({'toolCount':len(tools),'digest':canonical_digest({'normalizationVersion':1,'tools':tools}),'hasCreateLayer':any(t['name']=='create_layer' for t in tools)}), flush=True)
asyncio.run(main())
"#;
    let root = Path::new(env!("CARGO_MANIFEST_DIR"))
        .ancestors()
        .nth(3)
        .unwrap()
        .join("apps/backend/agent-server");
    let mut command = tokio::process::Command::new(root.join(".venv/Scripts/python.exe"));
    command
        .args(["-B", "-c", script])
        .current_dir(root)
        .env_clear()
        .stdin(std::process::Stdio::piped())
        .stdout(std::process::Stdio::piped())
        .stderr(std::process::Stdio::null())
        .kill_on_drop(true);
    for name in [
        "SystemRoot",
        "WINDIR",
        "TEMP",
        "TMP",
        "PATH",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
    ] {
        if let Some(value) = std::env::var_os(name) {
            command.env(name, value);
        }
    }
    let mut child = command.spawn().unwrap();
    let mut stdin = child.stdin.take().unwrap();
    stdin
        .write_all(&serde_json::to_vec(descriptor).unwrap())
        .await
        .unwrap();
    stdin.write_all(b"\n").await.unwrap();
    drop(stdin);
    let output = tokio::time::timeout(std::time::Duration::from_secs(25), child.wait_with_output())
        .await
        .expect("bounded actual MCP metadata query")
        .unwrap();
    assert!(
        output.status.success(),
        "actual MCP declaration query failed"
    );
    serde_json::from_slice(&output.stdout).unwrap()
}

#[cfg(windows)]
impl super::super::rhino::yak::YakProcessRunner for InstalledRhinoYakFixture {
    fn run(
        &self,
        command: super::super::rhino::yak::YakCommand,
    ) -> Result<super::super::rhino::yak::YakOutput, PluginError> {
        let mut result = super::super::rhino::yak::YakProcessRunner::run(&self.0, command)?;
        result.stdout = String::from_utf8(result.stdout)
            .unwrap()
            .replace("(0.1.0)", &format!("({})", self.1))
            .into_bytes();
        Ok(result)
    }
}

#[cfg(windows)]
#[tokio::test(flavor = "multi_thread", worker_threads = 3)]
#[ignore = "requires HOST_RHINO_ARTIFACT_ARCHIVE and its paired .receipt.json development candidate"]
async fn installed_rhino_candidate_bootstraps_private_native_context_and_withdraws_after_eof() {
    use super::super::host::installer::NativeActivationStateV2;

    let archive = PathBuf::from(std::env::var_os("HOST_RHINO_ARTIFACT_ARCHIVE").unwrap());
    let bytes = std::fs::read(&archive).unwrap();
    let receipt_path = archive.with_extension("receipt.json");
    let mut candidate: serde_json::Value =
        serde_json::from_slice(&std::fs::read(receipt_path).unwrap()).unwrap();
    // Only the receipt envelope is re-signed by the explicit test authority.
    // ZIP, signed root, file inventory, schemas and native payload stay byte-exact.
    assert_eq!(candidate["archive"]["sha256"], sha256(&bytes));
    assert_eq!(candidate["archive"]["byteLength"], bytes.len() as u64);
    let version = candidate["release"]["pluginVersion"]
        .as_str()
        .unwrap()
        .to_owned();
    candidate["archive"]["url"] = serde_json::json!(format!(
        "https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-rhino-v{version}/rhino-{version}-windows-x86_64.zip"
    ));
    candidate["publisherKeyId"] = serde_json::json!("fixture");
    candidate["notBefore"] = serde_json::json!(1);
    candidate["expiresAt"] = serde_json::json!(9999);
    candidate["signature"] = serde_json::json!("");
    let mut receipt: crate::plugins::host::catalog::SignedReleaseV1 =
        serde_json::from_value(candidate).unwrap();
    let key = SigningKey::from_bytes(&[9; 32]);
    receipt.signature = key
        .sign(&receipt.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    let trust = PublisherTrust::with_scopes(
        [("fixture".into(), key.verifying_key().to_bytes())],
        [(
            "fixture".into(),
            PublisherScope {
                repository_identity: OFFICIAL_REPOSITORY.into(),
                release_packages: BTreeSet::from(["rhino".into()]),
                marketplace_packages: BTreeSet::from(["rhino".into()]),
            },
        )],
    );
    let verified = trust.verify(&receipt, 10, None).unwrap();
    let directory = tempfile::tempdir().unwrap();
    let mut market = MarketplaceClient::open(directory.path(), trust).unwrap();
    market
        .refresh_tree(
            &OfficialSourceV1::approved(),
            &"1".repeat(40),
            market_files(receipt, &bytes, 1, vec![]),
            10,
        )
        .unwrap();
    let mut manager = PluginManager::open_with_market(directory.path(), market).unwrap();
    let runner = Arc::new(InstalledRhinoYakFixture(
        NativeYakFixture::default(),
        version,
    ));
    let package = super::super::rhino::Package::with_runner(
        manager.installer.clone(),
        &directory.path().join("rhino-native-state"),
        runner.clone(),
        [4; 32],
    )
    .unwrap();
    *package.software_evidence.lock().unwrap() = Some(vec![]);
    Arc::get_mut(&mut manager).unwrap().packages.rhino = Arc::new(package);
    let mut zip = zip::ZipArchive::new(Cursor::new(&bytes)).unwrap();
    let mut root = Vec::new();
    zip.by_name("plugin.json")
        .unwrap()
        .read_to_end(&mut root)
        .unwrap();
    let request = super::super::commands::InstallPluginRequestV3 {
        package_id: "rhino".into(),
        expected_revision: 1,
        request_id: uuid::Uuid::new_v4(),
    };
    let operation = manager.create_generic_install(&request, &verified).unwrap();
    manager
        .commit_generic_package(
            &operation.operation_id,
            &request,
            &verified,
            &root,
            10,
            bytes,
        )
        .await
        .unwrap_or_else(|error| {
            panic!(
                "actual candidate install failed: {error:?}; stage={:?}",
                manager
                    .operations
                    .entry(&operation.operation_id)
                    .unwrap()
                    .operation
                    .stage
            )
        });
    manager
        .finish_generic_install(&operation.operation_id, Ok(()))
        .unwrap();
    assert!(manager.installer.package_records().unwrap()[0].enabled);
    show_rhino_software(&directory, &manager);
    let (mut child, stdin, endpoint) =
        super::process_test_fixture::live_control_agent_endpoint(&manager).await;
    let activated = manager
        .activate_generic_native(&operation.operation_id, "rhino")
        .await;
    activated.unwrap();
    assert_eq!(runner.0.installs.load(Ordering::SeqCst), 1);

    let record = manager.installer.package_records().unwrap().remove(0);
    assert_eq!(record.generation, 0);
    assert_eq!(
        record.native_activation,
        NativeActivationStateV2::PendingStart
    );

    // Run assertions in a joined task so an assertion panic still reaches the
    // outer owner shutdown, including the real installed Python process.
    let mut exercise =
        tokio::spawn({
            let manager = manager.clone();
            async move {
                let (mut session, client) = installed_rhino_native_peer(&manager, &record)
                    .await
                    .unwrap();
                let native_token = session.bridge_token().to_owned();
                assert_eq!(session.generation(), 2);
                let (finished, completion) = tokio::sync::oneshot::channel();
                let observer = tauri::async_runtime::spawn({
                    let manager = manager.clone();
                    let record = record.clone();
                    async move {
                        let result = manager
                            .observe_rhino_native_peer(&record, &mut session)
                            .await;
                        let _ = finished.send(result);
                    }
                });
                *manager.rhino_listener.lock().await = Some(observer);
                let descriptor = tokio::time::timeout(std::time::Duration::from_secs(90), async {
                    loop {
                        let owned = manager
                            .owned_managed
                            .lock()
                            .unwrap()
                            .get(&record.connector_instance_id)
                            .cloned();
                        if let Some(owned) = owned {
                            if manager.rhino_lifecycle.phase() == LifecyclePhase::Ready {
                                assert_eq!(owned.native_lease_generation, Some(2));
                                break serde_json::to_value(&owned.descriptor).unwrap();
                            }
                        }
                        tokio::time::sleep(std::time::Duration::from_millis(50)).await;
                    }
                })
                .await
                .expect("actual installed Provider must pass Agent MCP discovery");
                assert_eq!(descriptor["generation"], 1);
                assert_eq!(
                    manager.installer.package_records().unwrap()[0].generation,
                    1
                );
                assert!(descriptor["bearerToken"] != native_token);
                assert!(!descriptor.to_string().contains(&native_token));
                assert!(descriptor.get("nativeContext").is_none());
                assert_eq!(descriptor["connectionState"], "connected",
                "authenticated installed native resource must be callable through the Agent gate");
                let discovered = installed_rhino_actual_metadata(&descriptor).await;
                assert_eq!(discovered["toolCount"], 70);
                assert_eq!(discovered["digest"], descriptor["toolCatalogDigest"]);
                assert_eq!(discovered["hasCreateLayer"], true);
                let public = serde_json::to_string(&manager.get("rhino").unwrap()).unwrap();
                let public_value: serde_json::Value = serde_json::from_str(&public).unwrap();
                assert_eq!(public_value["connectionSettings"]["state"], "connected");
                assert!(!public.contains(&native_token));
                assert!(!public.contains(descriptor["bearerToken"].as_str().unwrap()));
                let status: serde_json::Value = reqwest::Client::new()
                    .get(format!("{endpoint}/plugin-runtime/status"))
                    .bearer_auth("host-live-control-fixture-0123456789abcdef")
                    .send()
                    .await
                    .unwrap()
                    .error_for_status()
                    .unwrap()
                    .json()
                    .await
                    .unwrap();
                assert!(!status.to_string().contains(&native_token));
                assert!(status["connectors"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .any(
                        |item| item["connectorInstanceId"] == record.connector_instance_id
                            && item["generation"] == 1
                            && item["status"] == "attached"
                    ));
                // No actual engineering call: the authenticated pipe is a test peer,
                // not Rhino. Closing it must remove readiness after MCP advanced.
                drop(client);
                tokio::time::timeout(std::time::Duration::from_secs(30), completion)
                    .await
                    .unwrap()
                    .unwrap()
                    .unwrap();
                assert_eq!(
                    manager
                        .rhino_lifecycle
                        .authenticated_bridge_generation()
                        .unwrap(),
                    None
                );
                let current = manager.installer.package_records().unwrap().remove(0);
                assert_eq!(current.generation, 1);
                assert_eq!(
                    current.native_activation,
                    NativeActivationStateV2::PendingStart
                );
                let view = manager.get("rhino").unwrap();
                assert!(!view.mcp_ready && !view.engineering_ready);
                assert!(
                    current.enabled,
                    "connection loss must preserve desired enablement"
                );
                // Missing Bridge is not evidence that a background write settled.
                let owned = manager
                    .owned_managed
                    .lock()
                    .unwrap()
                    .get(&record.connector_instance_id)
                    .cloned()
                    .unwrap();
                assert!(owned
                    .process
                    .lock()
                    .await
                    .as_mut()
                    .unwrap()
                    .is_running()
                    .unwrap());
                owned
            }
        });
    let result = tokio::time::timeout(std::time::Duration::from_secs(150), &mut exercise).await;
    if result.is_err() {
        exercise.abort();
        let _ = exercise.await;
    }
    manager.shutdown().await;
    drop(stdin);
    if tokio::time::timeout(std::time::Duration::from_secs(10), child.wait())
        .await
        .is_err()
    {
        child.kill().await.unwrap();
        child.wait().await.unwrap();
        panic!("owned Agent control fixture did not shut down gracefully");
    }
    let owned = result
        .expect("bounded installed-artifact exercise")
        .unwrap();
    assert!(
        owned.process.lock().await.is_none(),
        "owned process must be reaped on Host shutdown"
    );
}

#[cfg(windows)]
async fn installed_rhino_native_peer(
    manager: &PluginManager,
    record: &super::super::host::installer::InstallationRecordV2,
) -> Result<
    (
        super::super::rhino::bridge_control::BridgeSession<tokio::io::DuplexStream>,
        tokio::io::DuplexStream,
    ),
    PluginError,
> {
    use super::super::rhino::bridge_control::*;
    use tokio::io::AsyncWriteExt;
    let evidence = manager
        .packages
        .rhino
        .software_evidence
        .lock()
        .unwrap()
        .as_ref()
        .unwrap()[0]
        .clone();
    let (pipe, mut client) = tokio::io::duplex(64 * 1024);
    let release = BridgeReleaseIdentity::from_release(&record.release)?;
    let registration = serde_json::json!({"schemaVersion":1,"kind":"register","protocol":"rhino-mcp-control-v1",
            "pluginId":release.plugin_id.to_string(),"bridgeVersion":release.bridge_version.to_string(),"bridgeContractVersion":release.contract_version,"rhinoMajor":8,
            "providerBuildId":release.provider_build_id,"contractDigest":release.contract_digest,"capabilityDigest":release.capability_digest});
    for value in [
        registration,
        serde_json::json!({"schemaVersion":1,"kind":"bridgeReady","generation":2,"port":45001,"capabilityDigest":release.capability_digest}),
    ] {
        let bytes = serde_json::to_vec(&value).unwrap();
        client
            .write_all(&(bytes.len() as u32).to_be_bytes())
            .await
            .unwrap();
        client.write_all(&bytes).await.unwrap();
    }
    let expected = BridgeProcessExpectation {
        user_sid: "S-1-5-21-controlled-fixture".into(),
        elevated: false,
        image_path: evidence.rhino_executable.clone().unwrap(),
        exact_build: evidence.file_version.clone(),
        architecture: evidence.architecture.clone(),
        executable_digest: evidence.executable_digest.clone(),
        supported_builds: vec!["8.26.25349.19001".into()],
    };
    let session = authenticate_registration(
        pipe,
        &expected,
        &release,
        BridgeAdmissionState {
            software: super::super::rhino::state::SoftwareStateV1::Compatible,
            installation: super::super::rhino::state::InstallationStateV1::ActivationPending,
        },
        2,
        &BridgeControlState::default(),
        |pid| {
            Ok(BridgeProcessEvidence {
                process_id: pid,
                user_sid: expected.user_sid.clone(),
                elevated: false,
                image_path: expected.image_path.clone(),
                file_version: expected.exact_build.clone(),
                architecture: expected.architecture.clone(),
                executable_digest: expected.executable_digest.clone(),
                is_alive: true,
                process_lifetime: None,
            })
        },
    )
    .await?;
    Ok((session, client))
}

#[cfg(windows)]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[ignore = "requires HOST_RFEM_ARTIFACT_ARCHIVE and adjacent unsigned-receipt.json development candidate"]
async fn installed_rfem_candidate_without_key_keeps_enabled_installation_and_signed_preview() {
    use super::super::host::{
        secrets::{CredentialValue, PluginSecretStore},
        types::PluginConnectionStateV1,
    };
    // No access to the user's Credential Manager. These presence queries can
    // only return None; they cannot read a real API Key or authenticate RFEM.
    #[derive(Default)]
    struct EmptyFixtureCredentials {
        reads: AtomicU64,
        writes: AtomicU64,
    }
    impl PluginSecretStore for EmptyFixtureCredentials {
        fn read(&self, _: &str) -> Result<Option<CredentialValue>, PluginError> {
            self.reads.fetch_add(1, Ordering::SeqCst);
            Ok(None)
        }
        fn write(&self, _: &str, _: &CredentialValue) -> Result<(), PluginError> {
            self.writes.fetch_add(1, Ordering::SeqCst);
            Err(PluginError::UnsupportedOperation)
        }
        fn delete(&self, _: &str) -> Result<(), PluginError> {
            self.writes.fetch_add(1, Ordering::SeqCst);
            Err(PluginError::UnsupportedOperation)
        }
        fn read_target(&self, _: &str) -> Result<Option<CredentialValue>, PluginError> {
            self.reads.fetch_add(1, Ordering::SeqCst);
            Ok(None)
        }
    }

    let archive = PathBuf::from(std::env::var_os("HOST_RFEM_ARTIFACT_ARCHIVE").unwrap());
    let bytes = std::fs::read(&archive).unwrap();
    let mut candidate: serde_json::Value = serde_json::from_slice(
        &std::fs::read(archive.parent().unwrap().join("unsigned-receipt.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(candidate["archive"]["sha256"], sha256(&bytes));
    assert_eq!(candidate["archive"]["byteLength"], bytes.len() as u64);
    candidate["archive"]["url"] = serde_json::json!("https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-dlubal-rfem-v0.1.0/dlubal-rfem-0.1.0-windows-x86_64-dlubal-rfem-6.zip");
    candidate["publisherKeyId"] = serde_json::json!("fixture");
    candidate["notBefore"] = serde_json::json!(1);
    candidate["expiresAt"] = serde_json::json!(9999);
    candidate["signature"] = serde_json::json!("");
    let mut receipt: crate::plugins::host::catalog::SignedReleaseV1 =
        serde_json::from_value(candidate).unwrap();
    let key = SigningKey::from_bytes(&[9; 32]);
    receipt.signature = key
        .sign(&receipt.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    let trust = PublisherTrust::with_scopes(
        [("fixture".into(), key.verifying_key().to_bytes())],
        [(
            "fixture".into(),
            PublisherScope {
                repository_identity: OFFICIAL_REPOSITORY.into(),
                release_packages: BTreeSet::from(["dlubal-rfem".into()]),
                marketplace_packages: BTreeSet::from(["dlubal-rfem".into()]),
            },
        )],
    );
    let verified = trust.verify(&receipt, 10, None).unwrap();
    let directory = tempfile::tempdir().unwrap();
    let mut market = MarketplaceClient::open(directory.path(), trust).unwrap();
    market
        .refresh_tree(
            &OfficialSourceV1::approved(),
            &"1".repeat(40),
            market_files(receipt, &bytes, 1, vec![]),
            10,
        )
        .unwrap();
    let mut manager = PluginManager::open_with_market(directory.path(), market).unwrap();
    let credentials = Arc::new(EmptyFixtureCredentials::default());
    let owner = Arc::get_mut(&mut manager).unwrap();
    owner.packages.dlubal_rfem = Arc::new(dlubal_rfem::Package::with_store(
        owner.installer.clone(),
        credentials.clone(),
        [0; 32],
    ));
    let mut zip = zip::ZipArchive::new(Cursor::new(&bytes)).unwrap();
    let mut root = Vec::new();
    zip.by_name("plugin.json")
        .unwrap()
        .read_to_end(&mut root)
        .unwrap();
    let request = super::super::commands::InstallPluginRequestV3 {
        package_id: "dlubal-rfem".into(),
        expected_revision: 1,
        request_id: uuid::Uuid::new_v4(),
    };
    let operation = manager.create_generic_install(&request, &verified).unwrap();
    manager
        .commit_generic_package(
            &operation.operation_id,
            &request,
            &verified,
            &root,
            10,
            bytes,
        )
        .await
        .unwrap();
    manager
        .finish_generic_install(&operation.operation_id, Ok(()))
        .unwrap();
    let record = manager.installer.package_records().unwrap().remove(0);
    manager
        .installer
        .verify_package_record(&record, manager.market.trust())
        .unwrap();
    assert!(record.enabled);
    assert_eq!(record.generation, 0);
    assert!(record.software_identity.is_none());
    let view = manager.get("dlubal-rfem").unwrap();
    assert!(view.enabled);
    assert_eq!(
        view.connection_settings.state,
        PluginConnectionStateV1::MissingSecret
    );
    assert!(!view.mcp_ready && !view.engineering_ready);
    assert!(view
        .connection_settings
        .secret_slots
        .iter()
        .any(|slot| slot.field_id == "dlubal-api-key"
            && slot.required_for_engineering
            && !slot.configured));
    let preview_bytes = manager
        .installer
        .package_file(&record, "tool-preview.json", 4 * 1024 * 1024)
        .unwrap();
    assert_eq!(sha256(&preview_bytes), record.release.tool_catalog_digest);
    let preview: serde_json::Value = serde_json::from_slice(&preview_bytes).unwrap();
    assert_eq!(preview["normalizationVersion"], 1);
    assert_eq!(preview["tools"].as_array().unwrap().len(), 8);
    let schema: serde_json::Value = serde_json::from_slice(
        &manager
            .installer
            .package_file(&record, "configuration.schema.json", 65536)
            .unwrap(),
    )
    .unwrap();
    assert!(schema["required"]
        .as_array()
        .unwrap()
        .iter()
        .any(|field| field == "dlubal-api-key"));
    let saved = manager
        .save_configuration(
            "dlubal-rfem",
            manager.installer.records().unwrap().revision,
            serde_json::json!({}),
        )
        .unwrap();
    assert_eq!(saved.values, serde_json::json!({}));
    assert_eq!(saved.configuration_schema["required"], schema["required"]);
    assert!(saved.secret_slots.iter().all(|slot| !slot.configured));
    assert_eq!(
        manager
            .get("dlubal-rfem")
            .unwrap()
            .connection_settings
            .state,
        PluginConnectionStateV1::MissingSecret
    );
    assert!(manager.owned_managed.lock().unwrap().is_empty());
    assert!(manager.failed_preparations.lock().unwrap().is_empty());
    assert!(manager.runtime.lock().unwrap().is_empty());
    assert_eq!(credentials.writes.load(Ordering::SeqCst), 0);
    manager.shutdown().await;
}

#[derive(Default)]
struct VerifyFixtureCredentials(StdMutex<BTreeMap<String, Vec<u8>>>);
impl super::super::host::secrets::PluginSecretStore for VerifyFixtureCredentials {
    fn read(
        &self,
        target: &str,
    ) -> Result<Option<super::super::host::secrets::CredentialValue>, PluginError> {
        self.0
            .lock()
            .unwrap()
            .get(target)
            .map(|value| super::super::host::secrets::CredentialValue::new(value.clone()))
            .transpose()
    }
    fn write(
        &self,
        target: &str,
        value: &super::super::host::secrets::CredentialValue,
    ) -> Result<(), PluginError> {
        self.0
            .lock()
            .unwrap()
            .insert(target.into(), value.expose().to_vec());
        Ok(())
    }
    fn delete(&self, target: &str) -> Result<(), PluginError> {
        self.0.lock().unwrap().remove(target);
        Ok(())
    }
    fn read_target(
        &self,
        target: &str,
    ) -> Result<Option<super::super::host::secrets::CredentialValue>, PluginError> {
        self.read(target)
    }
    fn write_target(
        &self,
        target: &str,
        value: &super::super::host::secrets::CredentialValue,
    ) -> Result<(), PluginError> {
        self.write(target, value)
    }
    fn delete_target(&self, target: &str) -> Result<(), PluginError> {
        self.delete(target)
    }
}

// Existing control-HTTP fixture behavior, with one explicit fixed diagnostic
// response. It never discovers or calls an engineering MCP tool or vendor API.
async fn verify_fixture_control(
    manager: &PluginManager,
) -> (Arc<AtomicU64>, tokio::task::JoinHandle<()>) {
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
    let diagnostics = Arc::new(AtomicU64::new(0));
    let counted = diagnostics.clone();
    let host = manager.host_generation.clone();
    let task = tokio::spawn(async move {
        let mut connectors = vec![];
        loop {
            let (mut stream, _) = listener.accept().await.unwrap();
            let mut bytes = Vec::new();
            let header_end = loop {
                let mut block = [0_u8; 4096];
                let count = stream.read(&mut block).await.unwrap();
                if count == 0 {
                    return;
                }
                bytes.extend_from_slice(&block[..count]);
                if let Some(end) = bytes.windows(4).position(|v| v == b"\r\n\r\n") {
                    break end + 4;
                }
                assert!(bytes.len() < 65536);
            };
            let headers = String::from_utf8_lossy(&bytes[..header_end]).to_ascii_lowercase();
            let length: usize = headers
                .lines()
                .find_map(|line| line.strip_prefix("content-length:"))
                .unwrap()
                .trim()
                .parse()
                .unwrap();
            assert!(length <= 4 * 1024 * 1024);
            while bytes.len() < header_end + length {
                let mut block = [0_u8; 4096];
                let count = stream.read(&mut block).await.unwrap();
                if count == 0 {
                    return;
                }
                bytes.extend_from_slice(&block[..count]);
            }
            let value: serde_json::Value =
                serde_json::from_slice(&bytes[header_end..header_end + length]).unwrap();
            let response = if headers.contains("/diagnostics/application-info ") {
                counted.fetch_add(1, Ordering::SeqCst);
                serde_json::json!({"schemaVersion":2,"operationId":value["operationId"],"generation":value["expectedGeneration"],
                    "revision":value["expectedRevision"],"secretRevision":value["expectedSecretRevision"],
                    "resourceRevision":value["expectedResourceRevision"],"kind":"applicationInfo",
                    "status":"connected","failureCategory":null})
            } else if headers.contains("/maintenance ") {
                serde_json::json!({"operationId":value["operationId"],"resource":value["resource"],
                    "revision":value["expectedRevision"],"status":"granted","threadIds":[]})
            } else if headers.contains("/drain ") {
                serde_json::json!({"schemaVersion":1,"inFlight":0,"status":"draining"})
            } else {
                if let Some(items) = value["connectors"].as_array() {
                    connectors = items
                        .iter()
                        .map(|item| {
                            serde_json::json!({"connectorInstanceId":item["connectorInstanceId"],
                        "generation":item["generation"],"status":"attached","inFlight":0})
                        })
                        .collect();
                }
                serde_json::json!({"schemaVersion":1,"hostGeneration":host,
                    "revision":value["revision"].as_u64().unwrap_or(1),"leaseActive":true,"connectors":connectors})
            };
            let body = serde_json::to_vec(&response).unwrap();
            stream.write_all(format!("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",body.len()).as_bytes()).await.unwrap();
            stream.write_all(&body).await.unwrap();
        }
    });
    let client = AgentPluginClient::new(
        &endpoint,
        "verify-fixture-private-control-0123456789abcdef".into(),
    )
    .unwrap()
    .with_registered_packages(manager.packages.package_ids());
    *manager.agent.write().await = Some(Arc::new(client));
    (diagnostics, task)
}

#[tokio::test]
async fn saved_key_immediate_verify_without_software_is_typed_and_does_not_dispatch() {
    let (_directory, mut manager, verified, bytes, root) =
        setup_package(false, "dlubal-rfem", true);
    let credentials = Arc::new(VerifyFixtureCredentials::default());
    let owner = Arc::get_mut(&mut manager).unwrap();
    let package =
        dlubal_rfem::Package::with_store(owner.installer.clone(), credentials.clone(), [0; 32]);
    *package.software_evidence.lock().unwrap() = Some(vec![]);
    owner.packages.dlubal_rfem = Arc::new(package);
    manager
        .installer
        .install_package(
            &verified,
            &bytes,
            &super::super::host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "2".repeat(32)),
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let (diagnostics, server) = verify_fixture_control(&manager).await;
    let saved = manager
        .set_secret_generic(super::super::commands::SetPluginSecretRequestV1 {
            package_id: "dlubal-rfem".into(),
            expected_revision: manager.installer.records().unwrap().revision,
            request_id: uuid::Uuid::new_v4(),
            field_id: "dlubal-api-key".into(),
            value: "isolated-not-a-real-api-key".into(),
        })
        .await;
    assert!(
        saved.is_ok(),
        "fixture Key must be saved before verification"
    );
    assert!(manager.owned_managed.lock().unwrap().is_empty());
    let result = manager
        .verify_connection(super::super::commands::VerifyPluginConnectionRequestV1 {
            package_id: "dlubal-rfem".into(),
            expected_revision: manager.installer.records().unwrap().revision,
            request_id: uuid::Uuid::new_v4(),
        })
        .await;
    let count = diagnostics.load(Ordering::SeqCst);
    let retained = !credentials.0.lock().unwrap().is_empty();
    manager.shutdown().await;
    server.abort();
    let view = result.expect("saved Key without software must return a typed connection state");
    assert_eq!(
        view.connection_settings.state,
        super::super::host::types::PluginConnectionStateV1::SoftwareUnavailable
    );
    assert!(view.enabled && !view.mcp_ready && !view.engineering_ready);
    assert!(view
        .connection_settings
        .secret_slots
        .iter()
        .any(|slot| slot.field_id == "dlubal-api-key" && slot.configured));
    assert!(retained);
    assert_eq!(count, 0);
    assert!(manager.owned_managed.lock().unwrap().is_empty());
}

#[tokio::test]
async fn unavailable_software_verification_revokes_old_proof_without_releasing_its_owner() {
    use super::super::host::types::PluginConnectionStateV1;
    for case in ["missing", "unsupported", "invalid"] {
        let (_directory, mut manager, record, owned) =
            managed_connection_policy_fixture(Some(true));
        let credentials = Arc::new(VerifyFixtureCredentials::default());
        let owner = Arc::get_mut(&mut manager).unwrap();
        let package =
            dlubal_rfem::Package::with_store(owner.installer.clone(), credentials.clone(), [0; 32]);
        let evidence = if case == "missing" {
            vec![]
        } else {
            let build = if case == "unsupported" {
                "6.14.0014.249"
            } else {
                "6.14.0013.249"
            };
            vec![dlubal_rfem::software::SoftwareEvidence {
                registry_identity: "isolated-policy-evidence".into(),
                canonical_executable: "C:/isolated-policy/RFEM6.exe".into(),
                registry_version: build.into(),
                file_version: build.into(),
                product_version: build.into(),
                architecture: "x86_64".into(),
                executable_digest: sha256(b"isolated-policy"),
                trusted_publisher: case != "invalid",
            }]
        };
        *package.software_evidence.lock().unwrap() = Some(evidence);
        owner.packages.dlubal_rfem = Arc::new(package);
        let (diagnostics, server) = verify_fixture_control(&manager).await;
        manager
            .set_secret_generic(super::super::commands::SetPluginSecretRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
                field_id: "dlubal-api-key".into(),
                value: "isolated-policy-not-a-real-api-key".into(),
            })
            .await
            .expect("save isolated Key before seeding the old policy evidence");
        // Publish a genuinely owned controlled process through the existing
        // maintenance/CAS finalizer. This remains policy evidence, not vendor
        // authentication; no synthetic idle or terminal fact is injected.
        let maintenance = manager
            .acquire_resource_maintenance("dlubal-rfem", uuid::Uuid::new_v4(), "configure")
            .await
            .unwrap();
        let current = manager.installer.configuration("dlubal-rfem").unwrap();
        let revision = manager.installer.records().unwrap().revision;
        let mut candidate =
            Some(super::super::host::runtime::shutdown_tests::owned_native_fixture(1, false).await);
        manager
            .finalize_prepared_resource(
                &maintenance,
                (revision, &current),
                (owned.descriptor, record.software_identity.as_ref().unwrap()),
                &mut candidate,
                None,
            )
            .await
            .unwrap();
        let owned = manager
            .owned_managed
            .lock()
            .unwrap()
            .get(&record.connector_instance_id)
            .cloned()
            .unwrap();
        *owned.verified.lock().unwrap() = Some(VerifiedConnection {
            generation: 1,
            configuration_revision: 1,
            resource_revision: 1,
            secret_revision: 1,
        });
        let result = manager
            .verify_connection(super::super::commands::VerifyPluginConnectionRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
            })
            .await;
        let proof_revoked = owned.verified.lock().unwrap().is_none();
        let owner_retained = manager
            .owned_managed
            .lock()
            .unwrap()
            .get(&record.connector_instance_id)
            .is_some_and(|current| Arc::ptr_eq(current, &owned));
        let key_retained = !credentials.0.lock().unwrap().is_empty();
        let count = diagnostics.load(Ordering::SeqCst);
        manager.shutdown().await;
        server.abort();
        let view = result.expect("unavailable observed software must return a typed refusal");
        assert_eq!(
            view.connection_settings.state,
            if case == "unsupported" {
                PluginConnectionStateV1::UnsupportedSoftwareVersion
            } else {
                PluginConnectionStateV1::SoftwareUnavailable
            },
            "{case}"
        );
        assert!(
            proof_revoked,
            "{case}: old authentication proof cannot survive current software refusal"
        );
        assert!(
            owner_retained,
            "{case}: software refusal is not a resource settlement proof"
        );
        assert!(key_retained);
        assert_eq!(count, 0);
    }
}

#[cfg(windows)]
#[tokio::test(flavor = "multi_thread", worker_threads = 3)]
#[ignore = "requires HOST_RFEM_ARTIFACT_ARCHIVE; Host scheduling contract only, synthetic Key and diagnostic response"]
async fn saved_key_immediate_verify_starts_installed_provider_without_background_reconcile() {
    // Real installed Provider process and bootstrap; fake isolated Key/software
    // observation and fixed Agent response. This is not vendor authentication.
    let archive = PathBuf::from(std::env::var_os("HOST_RFEM_ARTIFACT_ARCHIVE").unwrap());
    let bytes = std::fs::read(&archive).unwrap();
    let mut candidate: serde_json::Value = serde_json::from_slice(
        &std::fs::read(archive.parent().unwrap().join("unsigned-receipt.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(candidate["archive"]["sha256"], sha256(&bytes));
    assert_eq!(candidate["archive"]["byteLength"], bytes.len() as u64);
    candidate["archive"]["url"] = serde_json::json!("https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-dlubal-rfem-v0.1.0/dlubal-rfem-0.1.0-windows-x86_64-dlubal-rfem-6.zip");
    candidate["publisherKeyId"] = serde_json::json!("fixture");
    candidate["notBefore"] = serde_json::json!(1);
    candidate["expiresAt"] = serde_json::json!(9999);
    candidate["signature"] = serde_json::json!("");
    let mut receipt: crate::plugins::host::catalog::SignedReleaseV1 =
        serde_json::from_value(candidate).unwrap();
    let key = SigningKey::from_bytes(&[9; 32]);
    receipt.signature = key
        .sign(&receipt.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    let trust = PublisherTrust::with_scopes(
        [("fixture".into(), key.verifying_key().to_bytes())],
        [(
            "fixture".into(),
            PublisherScope {
                repository_identity: OFFICIAL_REPOSITORY.into(),
                release_packages: BTreeSet::from(["dlubal-rfem".into()]),
                marketplace_packages: BTreeSet::from(["dlubal-rfem".into()]),
            },
        )],
    );
    let verified = trust.verify(&receipt, 10, None).unwrap();
    let directory = tempfile::tempdir().unwrap();
    let mut market = MarketplaceClient::open(directory.path(), trust).unwrap();
    market
        .refresh_tree(
            &OfficialSourceV1::approved(),
            &"1".repeat(40),
            market_files(receipt, &bytes, 1, vec![]),
            10,
        )
        .unwrap();
    let mut manager = PluginManager::open_with_market(directory.path(), market).unwrap();

    let credentials = Arc::new(VerifyFixtureCredentials::default());
    let owner = Arc::get_mut(&mut manager).unwrap();
    let package =
        dlubal_rfem::Package::with_store(owner.installer.clone(), credentials.clone(), [0; 32]);
    *package.software_evidence.lock().unwrap() =
        Some(vec![dlubal_rfem::software::SoftwareEvidence {
            registry_identity: "isolated-test-observation".into(),
            canonical_executable: "C:/isolated-test/RFEM6.exe".into(),
            registry_version: "6.14.0013.249".into(),
            file_version: "6.14.0013.249".into(),
            product_version: "6.14.0013.249".into(),
            architecture: "x86_64".into(),
            executable_digest: sha256(b"isolated-test-software-evidence"),
            trusted_publisher: true,
        }]);
    owner.packages.dlubal_rfem = Arc::new(package);
    let mut zip = zip::ZipArchive::new(Cursor::new(&bytes)).unwrap();
    let mut root = Vec::new();
    zip.by_name("plugin.json")
        .unwrap()
        .read_to_end(&mut root)
        .unwrap();
    let request = super::super::commands::InstallPluginRequestV3 {
        package_id: "dlubal-rfem".into(),
        expected_revision: 1,
        request_id: uuid::Uuid::new_v4(),
    };
    let operation = manager.create_generic_install(&request, &verified).unwrap();
    manager
        .commit_generic_package(
            &operation.operation_id,
            &request,
            &verified,
            &root,
            10,
            bytes,
        )
        .await
        .unwrap();
    manager
        .finish_generic_install(&operation.operation_id, Ok(()))
        .unwrap();

    let (diagnostics, server) = verify_fixture_control(&manager).await;
    // No configure_agent/background loop is started. The first explicit Verify
    // must prepare its own resource through the existing Host ensure path.
    assert!(!manager.reconciliation_started.load(Ordering::Acquire));
    let exercise = tokio::spawn({
        let manager = manager.clone();
        async move {
            manager
                .set_secret_generic(super::super::commands::SetPluginSecretRequestV1 {
                    package_id: "dlubal-rfem".into(),
                    expected_revision: manager.installer.records().unwrap().revision,
                    request_id: uuid::Uuid::new_v4(),
                    field_id: "dlubal-api-key".into(),
                    value: "isolated-not-a-real-api-key".into(),
                })
                .await
                .expect("save isolated fixture Key without starting a Provider");
            assert!(manager.owned_managed.lock().unwrap().is_empty());
            let verified = manager
                .verify_connection(super::super::commands::VerifyPluginConnectionRequestV1 {
                    package_id: "dlubal-rfem".into(),
                    expected_revision: manager.installer.records().unwrap().revision,
                    request_id: uuid::Uuid::new_v4(),
                })
                .await;
            let owned = manager
                .owned_managed
                .lock()
                .unwrap()
                .values()
                .next()
                .cloned();
            let live = if let Some(owned) = owned {
                let mut process = owned.process.lock().await;
                process
                    .as_mut()
                    .is_some_and(|process| process.is_running().unwrap())
            } else {
                false
            };
            if let Ok(first) = &verified {
                assert_eq!(
                    first.connection_settings.state,
                    super::super::host::types::PluginConnectionStateV1::Connected
                );
                let old = manager
                    .owned_managed
                    .lock()
                    .unwrap()
                    .values()
                    .next()
                    .cloned()
                    .unwrap();
                assert!(old.verified.lock().unwrap().is_some());
                {
                    let mut evidence = manager
                        .packages
                        .dlubal_rfem
                        .software_evidence
                        .lock()
                        .unwrap();
                    evidence.as_mut().unwrap()[0].executable_digest =
                        sha256(b"replacement-isolated-software-evidence");
                }
                let replacement_identity = manager
                    .packages
                    .dlubal_rfem
                    .detect()
                    .unwrap()
                    .remove(0)
                    .safe_identity;
                assert_ne!(
                    replacement_identity,
                    serde_json::to_value(&old.descriptor).unwrap()["softwareIdentity"]
                );
                let replacement = manager.verify_connection(super::super::commands::VerifyPluginConnectionRequestV1 {
                    package_id:"dlubal-rfem".into(),expected_revision:manager.installer.records().unwrap().revision,
                    request_id:uuid::Uuid::new_v4(),
                }).await.expect("a newly detected compatible software identity must prepare its own Provider resource");
                assert_eq!(
                    replacement.connection_settings.state,
                    super::super::host::types::PluginConnectionStateV1::Connected
                );
                let replacement_owner = manager
                    .owned_managed
                    .lock()
                    .unwrap()
                    .values()
                    .next()
                    .cloned()
                    .unwrap();
                assert!(!Arc::ptr_eq(&old, &replacement_owner));
                let replacement_descriptor =
                    serde_json::to_value(&replacement_owner.descriptor).unwrap();
                assert_eq!(replacement_descriptor["generation"], 2);
                assert_eq!(
                    replacement_descriptor["softwareIdentity"],
                    replacement_identity
                );
                let old = replacement_owner;

                *manager
                    .packages
                    .dlubal_rfem
                    .software_evidence
                    .lock()
                    .unwrap() = Some(vec![]);
                let second = manager.verify_connection(super::super::commands::VerifyPluginConnectionRequestV1 {
                    package_id:"dlubal-rfem".into(),expected_revision:manager.installer.records().unwrap().revision,
                    request_id:uuid::Uuid::new_v4(),
                }).await.expect("software loss must return a typed refusal without destroying the old resource");
                assert_eq!(
                    second.connection_settings.state,
                    super::super::host::types::PluginConnectionStateV1::SoftwareUnavailable
                );
                assert!(second.mcp_ready && !second.engineering_ready);
                let public = manager.get("dlubal-rfem").unwrap();
                assert!(public.mcp_ready && !public.engineering_ready);
                assert!(old.verified.lock().unwrap().is_none());
                let current = manager
                    .owned_managed
                    .lock()
                    .unwrap()
                    .values()
                    .next()
                    .cloned()
                    .unwrap();
                assert!(Arc::ptr_eq(&old, &current));
                let mut process = current.process.lock().await;
                assert!(
                    process
                        .as_mut()
                        .is_some_and(|process| process.is_running().unwrap()),
                    "software refusal must not kill an unsettled owned Provider"
                );
            }
            (verified, live)
        }
    });
    let outcome = exercise.await;
    let count = diagnostics.load(Ordering::SeqCst);
    let retained = !credentials.0.lock().unwrap().is_empty();
    let generation = manager.installer.package_records().unwrap()[0].generation;
    manager.shutdown().await;
    server.abort();
    let (result, live) = outcome.unwrap();
    let view =
        result.expect("first explicit Verify must prepare and verify its installed Provider");
    assert!(
        live,
        "the actual installed embedded-Python Provider must be running before cleanup"
    );
    assert_eq!(generation, 2);
    assert_eq!(
        count, 2,
        "each of the two explicit compatible requests issues one fixed diagnostic; software loss issues none"
    );
    assert_eq!(
        view.connection_settings.state,
        super::super::host::types::PluginConnectionStateV1::Connected
    );
    assert!(view.enabled && view.mcp_ready && view.engineering_ready);
    assert!(retained);
    assert!(manager.owned_managed.lock().unwrap().is_empty());
}

// Host replacement regression only: owned native fixture processes and the same
// fixed diagnostic control fixture used by the installed RFEM test. No vendor API.
#[tokio::test]
async fn compatible_software_identity_replacement_settles_owned_process_with_verify_control() {
    use super::super::host::agent_contract_validation::decode_private_control;
    let mut fixture = ReplacementFixture::new().await;
    let (diagnostics, verify_server) = verify_fixture_control(&fixture.manager).await;
    // Switching the isolated Agent must use the production reset boundary:
    // the new server has not accepted the previous server's publication.
    let client = fixture.manager.agent.write().await.take().unwrap();
    let client = Arc::try_unwrap(client).ok().unwrap();
    fixture
        .manager
        .reconciliation_started
        .store(true, Ordering::Release);
    fixture
        .manager
        .rhino_listener_started
        .store(true, Ordering::Release);
    fixture
        .manager
        .configure_agent(client, Arc::new(|_| {}))
        .await;
    fixture.maintenance = fixture
        .manager
        .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "configure")
        .await
        .unwrap();
    fixture.software.safe_identity = format!("si_{}", "b".repeat(32));
    let mut target = serde_json::to_value(&fixture.target).unwrap();
    target["softwareIdentity"] = serde_json::json!(fixture.software.safe_identity);
    fixture.target = decode_private_control(&serde_json::to_vec(&target).unwrap()).unwrap();
    let old = fixture.old.clone();
    let outcome = fixture.finish().await;
    let current = fixture
        .manager
        .owned_managed
        .lock()
        .unwrap()
        .get(old.descriptor.connector_instance_id.as_str())
        .cloned()
        .unwrap();
    let old_stopped = old.process.lock().await.is_none();
    let terminal = old.terminal.lock().unwrap().clone();
    let retired = current.retired.lock().unwrap().clone();
    let new_live = if let Some(process) = current.process.lock().await.as_mut() {
        process.is_running().unwrap()
    } else {
        false
    };
    let expected_identity = fixture.software.safe_identity.clone();
    let diagnostic_count = diagnostics.load(Ordering::SeqCst);
    fixture.cleanup().await;
    verify_server.abort();
    let descriptor =
        outcome.expect("compatible identity replacement must settle its exact old owned process");
    assert_eq!(
        serde_json::to_value(&descriptor).unwrap()["softwareIdentity"],
        expected_identity
    );
    assert_eq!(descriptor.generation.get(), 2);
    assert!(old_stopped && new_live);
    assert!(!Arc::ptr_eq(&old, &current));
    let terminal = terminal.expect("stopped old owner must retain its actual empty-tree proof");
    assert_eq!(
        terminal.view.state,
        super::super::host::runtime::ExecutionState::Idle
    );
    assert_eq!(terminal.view.generation, 1);
    assert!(terminal.view.sequence > 0 && !terminal.operation_id.is_nil());
    assert_eq!(retired.len(), 1);
    assert_eq!(retired[0].view.generation, 1);
    assert_eq!(
        diagnostic_count, 0,
        "Host replacement must not call an engineering diagnostic"
    );
}

// Handover policy with actual owned processes. The fixture Agent grants a typed
// prospective release reference; this does not claim a real R2 artifact install.
#[tokio::test]
async fn prepared_handover_preserves_cross_release_terminal_and_refuses_live_old_release() {
    use super::super::host::agent_contract_validation::decode_private_control;
    for (case, different_release, stop_under_original_grant) in [
        ("same release", false, false),
        ("different release terminal", true, true),
        ("different release live", true, false),
    ] {
        let fixture = ReplacementFixture::new().await;
        if stop_under_original_grant {
            fixture
                .manager
                .stop_owned_under_grant(&fixture.old, &fixture.maintenance)
                .await
                .unwrap();
        }
        let original_terminal = fixture.old.terminal.lock().unwrap().clone();
        let next_grant = if different_release {
            let mut request = serde_json::to_value(&fixture.maintenance.request).unwrap();
            request["operationId"] = serde_json::json!(uuid::Uuid::new_v4());
            let current_version = request["resource"]["pluginVersion"].clone();
            request["resource"]["pluginVersion"] = serde_json::json!("0.2.0");
            assert_ne!(request["resource"]["pluginVersion"], current_version);
            let request = decode_private_control(&serde_json::to_vec(&request).unwrap()).unwrap();
            let agent = fixture.manager.agent.read().await.clone().unwrap();
            let decision = agent.request_maintenance(&request).await.unwrap();
            Some(ResourceMaintenance {
                agent,
                request,
                decision,
            })
        } else {
            None
        };
        let grant = next_grant.as_ref().unwrap_or(&fixture.maintenance);
        let outcome = fixture
            .manager
            .handover_prepared_resource(&fixture.old, grant)
            .await;
        let live = fixture
            .old
            .process
            .lock()
            .await
            .as_mut()
            .is_some_and(|process| process.is_running().unwrap());
        let terminal = fixture.old.terminal.lock().unwrap().clone();
        fixture.cleanup().await;
        if different_release && !stop_under_original_grant {
            assert!(
                outcome.is_err(),
                "{case}: a new release grant cannot stop an old live release"
            );
            assert!(
                live,
                "{case}: rejected handover must preserve the old process"
            );
            assert!(terminal.is_none(), "{case}: no invented terminal proof");
        } else {
            assert!(outcome.is_ok(), "{case}: {outcome:?}");
            assert!(!live, "{case}: old process must be proved stopped");
            let terminal = terminal.expect("actual old owner terminal proof must remain");
            assert_eq!(
                terminal.view.state,
                super::super::host::runtime::ExecutionState::Idle
            );
            assert!(terminal.view.sequence > 0);
            if let Some(original) = original_terminal {
                assert_eq!(
                    terminal.operation_id, original.operation_id,
                    "{case}: do not rewrite proof with a different release's grant"
                );
                assert_eq!(terminal.view, original.view);
                assert_eq!(
                    serde_json::to_value(&terminal.descriptor).unwrap(),
                    serde_json::to_value(&original.descriptor).unwrap()
                );
            }
        }
    }
}
