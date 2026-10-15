use desktop_core::plugins::{
    dlubal_rfem::secrets::{credential_target, PluginSecretStore, SecretService, SecretValue},
    host::{installer::Installer, types::PluginError},
};
use std::{
    collections::BTreeMap,
    fs,
    sync::{atomic::AtomicBool, Arc, Mutex},
};

#[path = "fixtures/plugins/mod.rs"]
mod fixtures;
use desktop_core::plugins::host as transaction_host;
#[path = "fixtures/plugins/transactions.rs"]
mod transactions;

#[derive(Default)]
struct Store(
    Mutex<BTreeMap<String, Vec<u8>>>,
    std::sync::atomic::AtomicU64,
    std::sync::atomic::AtomicU64,
);
impl PluginSecretStore for Store {
    fn read_target(&self, target: &str) -> Result<Option<SecretValue>, PluginError> {
        self.read(target)
    }
    fn write_target(&self, target: &str, value: &SecretValue) -> Result<(), PluginError> {
        self.write(target, value)
    }
    fn delete_target(&self, target: &str) -> Result<(), PluginError> {
        self.delete(target)
    }
    fn read(&self, connector: &str) -> Result<Option<SecretValue>, PluginError> {
        self.2.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        self.0
            .lock()
            .unwrap()
            .get(connector)
            .cloned()
            .map(SecretValue::new)
            .transpose()
    }
    fn write(&self, connector: &str, value: &SecretValue) -> Result<(), PluginError> {
        self.1.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        self.0
            .lock()
            .unwrap()
            .insert(connector.into(), value.expose().to_vec());
        Ok(())
    }
    fn delete(&self, connector: &str) -> Result<(), PluginError> {
        self.1.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        self.0.lock().unwrap().remove(connector);
        Ok(())
    }
}

type SlotFixture = (
    tempfile::TempDir,
    Arc<Installer>,
    Arc<Store>,
    transaction_host::secrets::SecretStore,
    transaction_host::agent_contract_generated::MaintenanceRequestV1,
    transaction_host::agent_contract_generated::MaintenanceDecisionV1,
);

fn generic_slot_fixture() -> SlotFixture {
    generic_slot_fixture_with_schema(None)
}

#[test]
fn verification_separates_agent_revision_from_store_and_projects_exact_marker() {
    use transaction_host::agent_contract_validation::decode_private_control;
    let (_root, installer, _native, service, original, decision) = generic_slot_fixture();
    service
        .set_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            0,
            &original,
            &decision,
            SecretValue::new(b"verification-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
    let (request, decision, completion) = grant_at(&installer, &original, 1, "configure");
    installer
        .acknowledge_configuration(&request, &decision, &completion)
        .unwrap();
    let (request, decision, completion) = grant_at(&installer, &original, 1, "verify");
    let mut request = serde_json::to_value(request).unwrap();
    let mut decision = serde_json::to_value(decision).unwrap();
    let mut completion = serde_json::to_value(completion).unwrap();
    request["expectedRevision"] = serde_json::json!(99);
    decision["revision"] = serde_json::json!(99);
    completion["expectedRevision"] = serde_json::json!(99);
    let request = decode_private_control(&serde_json::to_vec(&request).unwrap()).unwrap();
    let decision = decode_private_control(&serde_json::to_vec(&decision).unwrap()).unwrap();
    let completion = decode_private_control(&serde_json::to_vec(&completion).unwrap()).unwrap();
    let saved = service.record_verification_with_owner_revision(
        "dlubal-api-key",
        (installer.records().unwrap().revision, 1, 1),
        &request,
        &decision,
        &completion,
    );
    assert!(
        saved.is_ok(),
        "Agent revision 99 must not substitute owner CAS: {saved:?}"
    );
    let configuration = installer.configuration("fixture-engineering").unwrap();
    assert_eq!(configuration.slots[0].verified_revision, Some(1));
    assert_eq!(configuration.slots[0].verified_resource_revision, Some(1));
    // A stored marker alone cannot prove current live transport in the Manager owner.
    let status = service
        .status("fixture-engineering", "dlubal-api-key", "mcp", true)
        .unwrap();
    assert_eq!(
        status.status,
        transaction_host::types::PluginConnectionStateV1::StoredUnverified
    );
}

#[test]
fn prepared_target_read_checks_new_slot_owner_without_relabeling_old_grant() {
    use transaction_host::agent_contract_validation::decode_private_control;
    let (_root, installer, native, service, original, decision) = generic_slot_fixture();
    let (request, ack, completion) = grant_at(&installer, &original, 0, "configure");
    installer
        .acknowledge_configuration(&request, &ack, &completion)
        .unwrap();
    let mut resource = serde_json::to_value(&original).unwrap();
    resource["expectedRevision"] = serde_json::json!(99);
    resource["resource"]["resourceRevision"] = serde_json::json!(1);
    let mut granted = serde_json::to_value(&decision).unwrap();
    granted["revision"] = serde_json::json!(99);
    granted["resource"] = resource["resource"].clone();
    let old_request = decode_private_control(&serde_json::to_vec(&resource).unwrap()).unwrap();
    let old_decision = decode_private_control(&serde_json::to_vec(&granted).unwrap()).unwrap();
    service
        .set_slot_with_owner_revision(
            "fixture-engineering",
            "dlubal-api-key",
            (installer.records().unwrap().revision, 1, 0),
            &old_request,
            &old_decision,
            SecretValue::new(b"prepared-target-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
    let desired = installer.configuration("fixture-engineering").unwrap();
    assert_eq!(desired.credential_bundle_revision().unwrap(), 1);
    let before = native.2.load(std::sync::atomic::Ordering::SeqCst);
    let result = service.read_for_prepared_target(
        "fixture-engineering",
        installer.records().unwrap().revision,
        &desired,
        &old_request,
        &old_decision,
    );
    assert!(
        result.is_ok(),
        "new desired slot needs separate prepared-target authority: {:?}",
        result.err()
    );
    assert_eq!(
        native.2.load(std::sync::atomic::Ordering::SeqCst),
        before + 1
    );
    assert_eq!(
        resource["resource"]["secretRevision"], 0,
        "old Agent grant must remain exact"
    );
    let calls = native.2.load(std::sync::atomic::Ordering::SeqCst);
    assert!(service
        .read_for_start(
            "fixture-engineering",
            (installer.records().unwrap().revision, desired.revision, 1),
            &old_request,
            &old_decision
        )
        .is_err());
    let mut stale = desired.clone();
    stale.slots[0].revision += 1;
    assert!(matches!(
        service.read_for_prepared_target(
            "fixture-engineering",
            installer.records().unwrap().revision,
            &stale,
            &old_request,
            &old_decision
        ),
        Err(PluginError::RevisionConflict)
    ));
    let mut verify = resource.clone();
    verify["action"] = serde_json::json!("verify");
    let verify = decode_private_control(&serde_json::to_vec(&verify).unwrap()).unwrap();
    assert!(matches!(
        service.read_for_prepared_target(
            "fixture-engineering",
            installer.records().unwrap().revision,
            &desired,
            &verify,
            &old_decision
        ),
        Err(PluginError::AttachmentRejected)
    ));
    assert!(service
        .read_for_prepared_target(
            "fixture-engineering",
            installer.records().unwrap().revision - 1,
            &desired,
            &old_request,
            &old_decision
        )
        .is_err());
    assert_eq!(
        native.2.load(std::sync::atomic::Ordering::SeqCst),
        calls,
        "invalid targets must cause zero native reads"
    );
    resource["resource"]["secretRevision"] = serde_json::json!(1);
    granted["resource"] = resource["resource"].clone();
    let key_one_request = decode_private_control(&serde_json::to_vec(&resource).unwrap()).unwrap();
    let key_one_decision = decode_private_control(&serde_json::to_vec(&granted).unwrap()).unwrap();
    service
        .set_slot_with_owner_revision(
            "fixture-engineering",
            "dlubal-api-key",
            (installer.records().unwrap().revision, 1, 1),
            &key_one_request,
            &key_one_decision,
            SecretValue::new(b"prepared-second-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
    let desired_two = installer.configuration("fixture-engineering").unwrap();
    assert_eq!(desired_two.credential_bundle_revision().unwrap(), 2);
    assert!(service
        .read_for_start(
            "fixture-engineering",
            (installer.records().unwrap().revision, 1, 2),
            &key_one_request,
            &key_one_decision
        )
        .is_err());
    let native_before = native.2.load(std::sync::atomic::Ordering::SeqCst);
    let values = service
        .read_for_prepared_target(
            "fixture-engineering",
            installer.records().unwrap().revision,
            &desired_two,
            &key_one_request,
            &key_one_decision,
        )
        .unwrap();
    assert!(values["dlubal-api-key"].expose() == b"prepared-second-fixture-only");
    assert_eq!(
        native.2.load(std::sync::atomic::Ordering::SeqCst),
        native_before + 1
    );
    assert_eq!(
        resource["resource"]["secretRevision"], 1,
        "old key-one resource stays exact"
    );
}

#[test]
fn secret_mutation_separates_agent_snapshot_revision_from_installer_cas() {
    use transaction_host::agent_contract_validation::decode_private_control;
    let (_root, installer, native, service, request, decision) = generic_slot_fixture();
    let mut request_json = serde_json::to_value(request).unwrap();
    request_json["expectedRevision"] = serde_json::json!(99);
    let request = decode_private_control(&serde_json::to_vec(&request_json).unwrap()).unwrap();
    let mut decision_json = serde_json::to_value(decision).unwrap();
    decision_json["revision"] = serde_json::json!(99);
    let decision = decode_private_control(&serde_json::to_vec(&decision_json).unwrap()).unwrap();
    assert_eq!(installer.records().unwrap().revision, 3);
    let status = service.set_slot_with_owner_revision(
        "fixture-engineering",
        "dlubal-api-key",
        (3, 1, 0),
        &request,
        &decision,
        SecretValue::new(b"owner-cas-fixture-only".to_vec()).unwrap(),
    );
    assert!(
        status.is_ok(),
        "matching Agent grant must not replace Installer CAS: {status:?}"
    );
    assert_eq!(native.1.load(std::sync::atomic::Ordering::SeqCst), 1);
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .slots[0]
            .observed_presence,
        Some(true)
    );
    let mut borrowed_request_json = request_json;
    borrowed_request_json["resource"]["secretRevision"] = serde_json::json!(1);
    let borrowed_request =
        decode_private_control(&serde_json::to_vec(&borrowed_request_json).unwrap()).unwrap();
    let mut borrowed_decision_json = decision_json;
    borrowed_decision_json["resource"]["secretRevision"] = serde_json::json!(1);
    borrowed_decision_json["status"] = serde_json::json!("busy");
    let busy =
        decode_private_control(&serde_json::to_vec(&borrowed_decision_json).unwrap()).unwrap();
    let before_reads = native.2.load(std::sync::atomic::Ordering::SeqCst);
    let revisions = (installer.records().unwrap().revision, 1, 1);
    assert!(service
        .read_for_start("fixture-engineering", revisions, &borrowed_request, &busy)
        .is_err());
    assert_eq!(
        native.2.load(std::sync::atomic::Ordering::SeqCst),
        before_reads
    );
    borrowed_decision_json["status"] = serde_json::json!("granted");
    let granted =
        decode_private_control(&serde_json::to_vec(&borrowed_decision_json).unwrap()).unwrap();
    let values = service
        .read_for_start(
            "fixture-engineering",
            revisions,
            &borrowed_request,
            &granted,
        )
        .unwrap();
    assert_eq!(values["dlubal-api-key"].expose(), b"owner-cas-fixture-only");
}

fn generic_slot_fixture_with_schema(schema: Option<serde_json::Value>) -> SlotFixture {
    generic_slot_fixture_with_fields(schema, None)
}

fn generic_slot_fixture_with_fields(
    schema: Option<serde_json::Value>,
    fields: Option<Vec<transaction_host::types::SecretSlotV1>>,
) -> SlotFixture {
    use desktop_core::plugins::host::{
        agent_contract_validation::decode_private_control, secrets::SecretStore,
    };
    let root = tempfile::tempdir().unwrap();
    let installer = Arc::new(Installer::open(root.path()).unwrap());
    let (verified, bytes, trusted_root, _, _) =
        transactions::signed_package_with_configuration_and_slots(
            false,
            false,
            "fixture-engineering",
            true,
            "0.1.0",
            schema.map(|s| serde_json::to_vec(&s).unwrap()),
            fields,
        );
    installer
        .install_package(
            &verified,
            &bytes,
            &desktop_core::plugins::host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "7".repeat(32)),
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &trusted_root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    installer
        .save_configuration(
            "fixture-engineering",
            2,
            0,
            &serde_json::json!({"type":"object","additionalProperties":false,"properties":{}}),
            serde_json::json!({}),
        )
        .unwrap();
    let operation = uuid::Uuid::new_v4().to_string();
    let resource = serde_json::json!({"identity":{"sourceIdentity":"github:XIAOYUGAN666/opendesign-plugins","packageId":"fixture-engineering"},
        "pluginVersion":"0.1.0","artifactVariantId":"windows-x86_64-fixture-engineering-1",
        "providerBuildId":verified.manifest().provider_build_id,"toolCatalogDigest":verified.manifest().tool_catalog_digest,
        "configurationRevision":1,"resourceRevision":1,"secretRevision":0});
    let request = decode_private_control(&serde_json::to_vec(&serde_json::json!({"operationId":operation,"resource":resource,"expectedRevision":3,"action":"configure"})).unwrap()).unwrap();
    let decision = decode_private_control(&serde_json::to_vec(&serde_json::json!({"operationId":operation,"resource":resource,"revision":3,"status":"granted","threadIds":[]})).unwrap()).unwrap();
    let native = Arc::new(Store::default());
    let service = SecretStore::new(installer.clone(), native.clone());
    (root, installer, native, service, request, decision)
}

fn two_slot_fixture() -> SlotFixture {
    let fields = ["dlubal-api-key", "secondary-key"];
    let schema = serde_json::json!({"type":"object","additionalProperties":false,"required":fields,"properties":{
        "dlubal-api-key":{"type":"string","format":"password","writeOnly":true},
        "secondary-key":{"type":"string","format":"password","writeOnly":true}}});
    generic_slot_fixture_with_fields(
        Some(schema),
        Some(
            fields
                .into_iter()
                .map(|field| transaction_host::types::SecretSlotV1 {
                    field_id: field.into(),
                    component_id: "fixture-engineering".into(),
                })
                .collect(),
        ),
    )
}

fn grant_at(
    installer: &Installer,
    original: &transaction_host::agent_contract_generated::MaintenanceRequestV1,
    bundle: u64,
    action: &str,
) -> (
    transaction_host::agent_contract_generated::MaintenanceRequestV1,
    transaction_host::agent_contract_generated::MaintenanceDecisionV1,
    transaction_host::agent_contract_generated::MaintenanceCompletionV1,
) {
    use transaction_host::agent_contract_validation::decode_private_control;
    let mut request = serde_json::to_value(original).unwrap();
    request["operationId"] = serde_json::json!(uuid::Uuid::new_v4().to_string());
    request["expectedRevision"] = serde_json::json!(installer.records().unwrap().revision);
    request["resource"]["secretRevision"] = serde_json::json!(bundle);
    request["action"] = serde_json::json!(action);
    if action == "uninstall" {
        // Saving desired configuration does not prepare an execution resource.
        // Settlement must identify the resource the Installer actually owns,
        // not the synthetic prospective configure resource in `original`.
        let package = request["resource"]["identity"]["packageId"]
            .as_str()
            .unwrap();
        request["resource"]["resourceRevision"] = serde_json::json!(
            installer
                .configuration(package)
                .unwrap()
                .effective_resource_revision
        );
    }
    let decision = serde_json::json!({"operationId":request["operationId"],"resource":request["resource"],
        "revision":request["expectedRevision"],"status":"granted","threadIds":[]});
    let mut completion = request.clone();
    completion["observed"] = serde_json::json!("completed");
    (
        decode_private_control(&serde_json::to_vec(&request).unwrap()).unwrap(),
        decode_private_control(&serde_json::to_vec(&decision).unwrap()).unwrap(),
        decode_private_control(&serde_json::to_vec(&completion).unwrap()).unwrap(),
    )
}

#[test]
fn retained_purge_requires_settlement_then_deletes_owned_slots_and_configuration() {
    let (_root, installer, native, service, original, _) = two_slot_fixture();
    for (field, bundle) in [("dlubal-api-key", 0), ("secondary-key", 1)] {
        let (request, decision, _) = grant_at(&installer, &original, bundle, "configure");
        service
            .set_slot_with_decision(
                "fixture-engineering",
                field,
                0,
                &request,
                &decision,
                SecretValue::new(b"purge-fixture-only".to_vec()).unwrap(),
            )
            .unwrap();
    }
    let (_, _, _, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", true, "0.1.0");
    let (request, finish, _) = grant_at(&installer, &original, 2, "uninstall");
    let operation = uuid::Uuid::parse_str(
        serde_json::to_value(&request).unwrap()["operationId"]
            .as_str()
            .unwrap(),
    )
    .unwrap();
    let before = installer.records().unwrap().revision;
    installer
        .prepare_package_uninstall("fixture-engineering", before, operation, &trust)
        .unwrap();
    installer
        .commit_package_uninstall(operation, before, &trust)
        .unwrap();
    assert_eq!(
        native.0.lock().unwrap().len(),
        2,
        "default uninstall keeps credentials"
    );
    let changes = native.1.load(std::sync::atomic::Ordering::SeqCst);
    assert!(installer
        .purge_retained_package(operation, before + 1, &trust, native.as_ref())
        .is_err());
    assert_eq!(
        native.1.load(std::sync::atomic::Ordering::SeqCst),
        changes,
        "missing ACK performs zero deletion"
    );
    // A mutually matching request/decision cannot authorize a resource revision
    // that was never prepared. Reject it without touching retained credentials.
    let mut wrong_request = serde_json::to_value(&request).unwrap();
    let actual_resource = wrong_request["resource"]["resourceRevision"]
        .as_u64()
        .unwrap();
    assert_eq!(actual_resource, 0);
    wrong_request["resource"]["resourceRevision"] = serde_json::json!(actual_resource + 1);
    let mut wrong_finish = serde_json::to_value(&finish).unwrap();
    wrong_finish["resource"] = wrong_request["resource"].clone();
    let wrong_request = transaction_host::agent_contract_validation::decode_private_control(
        &serde_json::to_vec(&wrong_request).unwrap(),
    )
    .unwrap();
    let wrong_finish = transaction_host::agent_contract_validation::decode_private_control(
        &serde_json::to_vec(&wrong_finish).unwrap(),
    )
    .unwrap();
    assert_eq!(
        installer
            .acknowledge_package_uninstall(operation, &wrong_request, &wrong_finish, &trust)
            .err(),
        Some(PluginError::AttachmentRejected)
    );
    assert!(!installer
        .retained_package_uninstall("fixture-engineering", &trust)
        .unwrap()
        .unwrap()
        .maintenance_acknowledged());
    assert!(installer
        .purge_retained_package(operation, before + 1, &trust, native.as_ref())
        .is_err());
    assert_eq!(native.1.load(std::sync::atomic::Ordering::SeqCst), changes);
    assert_eq!(native.0.lock().unwrap().len(), 2);
    let acknowledged = installer
        .acknowledge_package_uninstall(operation, &request, &finish, &trust)
        .unwrap();
    assert!(acknowledged.maintenance_acknowledged());
    let purged = installer
        .purge_retained_package(operation, before + 1, &trust, native.as_ref())
        .unwrap();
    assert!(purged.purge_completed());
    assert!(native.0.lock().unwrap().is_empty());
    assert_eq!(
        native.1.load(std::sync::atomic::Ordering::SeqCst),
        changes + 2
    );
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .revision,
        0
    );
    installer
        .purge_retained_package(operation, before + 1, &trust, native.as_ref())
        .unwrap();
    assert_eq!(
        native.1.load(std::sync::atomic::Ordering::SeqCst),
        changes + 2,
        "completed retry never deletes again"
    );
}

#[test]
fn multi_slot_bundle_revision_is_distinct_from_field_cas_and_verification() {
    let (_root, installer, native, service, original, _) = two_slot_fixture();
    for (field, expected, bundle) in [
        ("dlubal-api-key", 0, 0),
        ("dlubal-api-key", 1, 1),
        ("secondary-key", 0, 2),
    ] {
        let (request, decision, _) = grant_at(&installer, &original, bundle, "configure");
        let saved = service.set_slot_with_decision(
            "fixture-engineering",
            field,
            expected,
            &request,
            &decision,
            SecretValue::new(b"two-slot-fixture-only".to_vec()).unwrap(),
        );
        assert!(
            saved.is_ok(),
            "field {field} CAS {expected} must accept current bundle {bundle}: {:?}",
            saved.err()
        );
    }
    let stored = installer.configuration("fixture-engineering").unwrap();
    let revisions: BTreeMap<_, _> = stored
        .slots
        .iter()
        .map(|slot| (slot.field_id.as_str(), slot.revision))
        .collect();
    assert_eq!(revisions["dlubal-api-key"], 2);
    assert_eq!(revisions["secondary-key"], 1);
    let (request, decision, completion) = grant_at(&installer, &original, 3, "configure");
    installer
        .acknowledge_configuration(&request, &decision, &completion)
        .unwrap();
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .effective_resource_revision,
        1
    );
    let (request, decision, completion) = grant_at(&installer, &original, 3, "verify");
    service
        .record_verification("dlubal-api-key", &request, &decision, &completion)
        .unwrap();
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .slots
            .iter()
            .find(|s| s.field_id == "dlubal-api-key")
            .unwrap()
            .verified_revision,
        Some(2)
    );
    let (request, decision, _) = grant_at(&installer, &original, 3, "configure");
    let writes = native.1.load(std::sync::atomic::Ordering::SeqCst);
    assert!(matches!(
        service.delete_slot_with_decision(
            "fixture-engineering",
            "secondary-key",
            0,
            &request,
            &decision
        ),
        Err(PluginError::RevisionConflict)
    ));
    assert_eq!(native.1.load(std::sync::atomic::Ordering::SeqCst), writes);
    service
        .set_slot_with_decision(
            "fixture-engineering",
            "secondary-key",
            1,
            &request,
            &decision,
            SecretValue::new(b"new-secondary-fixture".to_vec()).unwrap(),
        )
        .unwrap();
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .credential_bundle_revision()
            .unwrap(),
        4
    );
    assert!(installer
        .configuration("fixture-engineering")
        .unwrap()
        .slots
        .iter()
        .all(|s| s.verified_revision.is_none()));
    let (request, decision, completion) = grant_at(&installer, &original, 3, "verify");
    assert!(matches!(
        service.record_verification("dlubal-api-key", &request, &decision, &completion),
        Err(PluginError::RevisionConflict)
    ));
}

#[derive(Default)]
struct FaultStore {
    native: Store,
    fail_mutation: AtomicBool,
    fail_read: AtomicBool,
}
impl PluginSecretStore for FaultStore {
    fn read(&self, id: &str) -> Result<Option<SecretValue>, PluginError> {
        if self.fail_read.load(std::sync::atomic::Ordering::SeqCst) {
            self.native
                .2
                .fetch_add(1, std::sync::atomic::Ordering::SeqCst);
            Err(PluginError::SecretStoreUnavailable)
        } else {
            self.native.read(id)
        }
    }
    fn write(&self, id: &str, value: &SecretValue) -> Result<(), PluginError> {
        self.native.write(id, value)?;
        if self.fail_mutation.load(std::sync::atomic::Ordering::SeqCst) {
            Err(PluginError::SecretStoreUnavailable)
        } else {
            Ok(())
        }
    }
    fn delete(&self, id: &str) -> Result<(), PluginError> {
        if self.fail_mutation.load(std::sync::atomic::Ordering::SeqCst) {
            self.native
                .1
                .fetch_add(1, std::sync::atomic::Ordering::SeqCst);
            Err(PluginError::SecretStoreUnavailable)
        } else {
            self.native.delete(id)
        }
    }
    fn read_target(&self, id: &str) -> Result<Option<SecretValue>, PluginError> {
        self.read(id)
    }
    fn write_target(&self, id: &str, value: &SecretValue) -> Result<(), PluginError> {
        self.write(id, value)
    }
    fn delete_target(&self, id: &str) -> Result<(), PluginError> {
        self.delete(id)
    }
}

#[test]
fn pending_native_intent_rejects_fresh_grants_for_every_slot_after_reopen() {
    let (root, installer, _, _, original, _) = two_slot_fixture();
    let native = Arc::new(FaultStore::default());
    native
        .fail_mutation
        .store(true, std::sync::atomic::Ordering::SeqCst);
    let service = transaction_host::secrets::SecretStore::new(installer.clone(), native.clone());
    let (request, decision, _) = grant_at(&installer, &original, 0, "configure");
    assert!(matches!(
        service.set_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            0,
            &request,
            &decision,
            SecretValue::new(b"uncertain-fixture-only".to_vec()).unwrap()
        ),
        Err(PluginError::SecretStateUnknown)
    ));
    drop(service);
    drop(installer);
    let installer = Arc::new(Installer::open(root.path()).unwrap());
    let service = transaction_host::secrets::SecretStore::new(installer.clone(), native.clone());
    let before =
        serde_json::to_value(installer.configuration("fixture-engineering").unwrap()).unwrap();
    let before_revision = installer.records().unwrap().revision;
    let before_bytes = native.native.0.lock().unwrap().clone();
    let before_calls = (
        native.native.1.load(std::sync::atomic::Ordering::SeqCst),
        native.native.2.load(std::sync::atomic::Ordering::SeqCst),
    );
    assert!(matches!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .credential_bundle_revision(),
        Err(PluginError::SecretStateUnknown)
    ));
    let (request, decision, completion) = grant_at(&installer, &original, 0, "configure");
    assert!(matches!(
        installer.acknowledge_configuration(&request, &decision, &completion),
        Err(PluginError::SecretStateUnknown)
    ));
    let (request, decision, completion) = grant_at(&installer, &original, 0, "verify");
    assert!(matches!(
        service.record_verification("secondary-key", &request, &decision, &completion),
        Err(PluginError::SecretStateUnknown)
    ));
    for field in ["dlubal-api-key", "secondary-key"] {
        let (request, decision, _) = grant_at(&installer, &original, 0, "configure");
        assert!(matches!(
            service.set_slot_with_decision(
                "fixture-engineering",
                field,
                0,
                &request,
                &decision,
                SecretValue::new(b"forbidden-retry-fixture".to_vec()).unwrap()
            ),
            Err(PluginError::SecretStateUnknown)
        ));
        assert_eq!(
            (
                native.native.1.load(std::sync::atomic::Ordering::SeqCst),
                native.native.2.load(std::sync::atomic::Ordering::SeqCst)
            ),
            before_calls,
            "unknown intent retry must not call native store"
        );
        assert!(matches!(
            service.delete_slot_with_decision("fixture-engineering", field, 0, &request, &decision),
            Err(PluginError::SecretStateUnknown)
        ));
    }
    assert_eq!(
        (
            native.native.1.load(std::sync::atomic::Ordering::SeqCst),
            native.native.2.load(std::sync::atomic::Ordering::SeqCst)
        ),
        before_calls,
        "an unknown package bundle must cause zero native read/write/delete calls"
    );
    assert_eq!(native.native.0.lock().unwrap().clone(), before_bytes);
    assert_eq!(installer.records().unwrap().revision, before_revision);
    assert_eq!(
        serde_json::to_value(installer.configuration("fixture-engineering").unwrap()).unwrap(),
        before
    );
}

#[test]
fn maximum_bundle_revision_refuses_single_field_changes_before_native_effects() {
    let (root, installer, native, service, original, _) = two_slot_fixture();
    for (field, bundle) in [("dlubal-api-key", 0), ("secondary-key", 1)] {
        let (request, decision, _) = grant_at(&installer, &original, bundle, "configure");
        service
            .set_slot_with_decision(
                "fixture-engineering",
                field,
                0,
                &request,
                &decision,
                SecretValue::new(b"maximum-fixture-only".to_vec()).unwrap(),
            )
            .unwrap();
    }
    // Test-owned authenticated snapshot: valid committed sum MAX, independent fields (MAX-1,1).
    let path = root.path().join("installations.jsonl");
    let content = fs::read_to_string(&path).unwrap();
    let mut line: serde_json::Value =
        serde_json::from_str(content.lines().last().unwrap()).unwrap();
    for slot in line["payload"]["configurations"][0]["slots"]
        .as_array_mut()
        .unwrap()
    {
        if slot["fieldId"] == "dlubal-api-key" {
            slot["revision"] = serde_json::json!(transaction_host::types::MAX_REVISION - 1);
        }
    }
    line["payloadSha256"] = serde_json::json!(transaction_host::trust::sha256(
        &transaction_host::trust::canonical_bytes(&line["payload"]).unwrap()
    ));
    use std::io::Write;
    let mut file = fs::OpenOptions::new().append(true).open(path).unwrap();
    file.write_all(&transaction_host::trust::canonical_bytes(&line).unwrap())
        .unwrap();
    file.write_all(b"\n").unwrap();
    file.sync_all().unwrap();
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .credential_bundle_revision()
            .unwrap(),
        transaction_host::types::MAX_REVISION
    );
    let (request, decision, _) = grant_at(
        &installer,
        &original,
        transaction_host::types::MAX_REVISION,
        "configure",
    );
    let calls = (
        native.1.load(std::sync::atomic::Ordering::SeqCst),
        native.2.load(std::sync::atomic::Ordering::SeqCst),
    );
    let revision = installer.records().unwrap().revision;
    assert!(matches!(
        service.set_slot_with_decision(
            "fixture-engineering",
            "secondary-key",
            1,
            &request,
            &decision,
            SecretValue::new(b"overflow-denied-only".to_vec()).unwrap()
        ),
        Err(PluginError::InvalidContract)
    ));
    assert!(matches!(
        service.delete_slot_with_decision(
            "fixture-engineering",
            "secondary-key",
            1,
            &request,
            &decision
        ),
        Err(PluginError::InvalidContract)
    ));
    assert_eq!(
        (
            native.1.load(std::sync::atomic::Ordering::SeqCst),
            native.2.load(std::sync::atomic::Ordering::SeqCst)
        ),
        calls
    );
    assert_eq!(installer.records().unwrap().revision, revision);
}

#[test]
fn pending_readback_settlement_only_observes_presence_and_never_replays_mutation() {
    let (_root, installer, _, _, original, _) = two_slot_fixture();
    let native = Arc::new(FaultStore::default());
    native
        .fail_mutation
        .store(true, std::sync::atomic::Ordering::SeqCst);
    let service = transaction_host::secrets::SecretStore::new(installer.clone(), native.clone());
    let (request, decision, _) = grant_at(&installer, &original, 0, "configure");
    assert!(matches!(
        service.set_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            0,
            &request,
            &decision,
            SecretValue::new(b"observed-only-fixture".to_vec()).unwrap()
        ),
        Err(PluginError::SecretStateUnknown)
    ));
    let before =
        serde_json::to_value(installer.configuration("fixture-engineering").unwrap()).unwrap();
    let revision = installer.records().unwrap().revision;
    let writes = native.native.1.load(std::sync::atomic::Ordering::SeqCst);
    let (request, decision, _) = grant_at(&installer, &original, 0, "configure");
    native
        .fail_read
        .store(true, std::sync::atomic::Ordering::SeqCst);
    assert!(service
        .reconcile_slot(
            "fixture-engineering",
            "dlubal-api-key",
            0,
            &request,
            &decision
        )
        .is_err());
    assert_eq!(installer.records().unwrap().revision, revision);
    assert_eq!(
        serde_json::to_value(installer.configuration("fixture-engineering").unwrap()).unwrap(),
        before
    );
    native
        .fail_read
        .store(false, std::sync::atomic::Ordering::SeqCst);
    let recovered = service.reconcile_slot(
        "fixture-engineering",
        "dlubal-api-key",
        0,
        &request,
        &decision,
    );
    assert!(
        recovered.is_ok(),
        "exact current readback must settle the unknown observation: {:?}",
        recovered.err()
    );
    let recovered = service
        .status(
            "fixture-engineering",
            "dlubal-api-key",
            "fixture-engineering",
            true,
        )
        .unwrap();
    assert!(recovered.configured);
    assert_eq!(
        recovered.status,
        transaction_host::types::PluginConnectionStateV1::StoredUnverified
    );
    assert_eq!(recovered.revision, 1);
    assert_eq!(
        native.native.1.load(std::sync::atomic::Ordering::SeqCst),
        writes
    );
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .credential_bundle_revision()
            .unwrap(),
        1
    );
    assert!(installer
        .configuration("fixture-engineering")
        .unwrap()
        .slots
        .iter()
        .all(|s| s.pending_revision.is_none() && s.verified_revision.is_none()));
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .slots[0]
            .observed_presence,
        Some(true)
    );
}

#[test]
fn reconciling_one_pending_slot_keeps_another_pending_bundle_unknown() {
    let (root, installer, _, _, original, _) = two_slot_fixture();
    let native = Arc::new(FaultStore::default());
    let service = transaction_host::secrets::SecretStore::new(installer.clone(), native.clone());
    let (request, decision, _) = grant_at(&installer, &original, 0, "configure");
    service
        .set_slot_with_decision(
            "fixture-engineering",
            "secondary-key",
            0,
            &request,
            &decision,
            SecretValue::new(b"old-secondary-only".to_vec()).unwrap(),
        )
        .unwrap();
    native
        .fail_mutation
        .store(true, std::sync::atomic::Ordering::SeqCst);
    let (request, decision, _) = grant_at(&installer, &original, 1, "configure");
    assert!(matches!(
        service.set_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            0,
            &request,
            &decision,
            SecretValue::new(b"unknown-primary-only".to_vec()).unwrap()
        ),
        Err(PluginError::SecretStateUnknown)
    ));
    // Represents a second unresolved intent left by the pre-fix owner, never a new admissible mutation.
    let path = root.path().join("installations.jsonl");
    let content = fs::read_to_string(&path).unwrap();
    let mut line: serde_json::Value =
        serde_json::from_str(content.lines().last().unwrap()).unwrap();
    for slot in line["payload"]["configurations"][0]["slots"]
        .as_array_mut()
        .unwrap()
    {
        if slot["fieldId"] == "secondary-key" {
            slot["pendingRevision"] = serde_json::json!(2);
        }
    }
    line["payloadSha256"] = serde_json::json!(transaction_host::trust::sha256(
        &transaction_host::trust::canonical_bytes(&line["payload"]).unwrap()
    ));
    use std::io::Write;
    let mut file = fs::OpenOptions::new().append(true).open(path).unwrap();
    file.write_all(&transaction_host::trust::canonical_bytes(&line).unwrap())
        .unwrap();
    file.write_all(b"\n").unwrap();
    file.sync_all().unwrap();
    let writes = native.native.1.load(std::sync::atomic::Ordering::SeqCst);
    let (request, decision, _) = grant_at(&installer, &original, 1, "configure");
    let observed = service
        .reconcile_slot(
            "fixture-engineering",
            "dlubal-api-key",
            0,
            &request,
            &decision,
        )
        .unwrap();
    assert!(observed.configured && observed.revision == 1);
    let configuration = installer.configuration("fixture-engineering").unwrap();
    assert!(matches!(
        configuration.credential_bundle_revision(),
        Err(PluginError::SecretStateUnknown)
    ));
    assert_eq!(
        configuration
            .slots
            .iter()
            .find(|s| s.field_id == "secondary-key")
            .unwrap()
            .pending_revision,
        Some(2)
    );
    let reads = native.native.2.load(std::sync::atomic::Ordering::SeqCst);
    assert!(matches!(
        service.status(
            "fixture-engineering",
            "dlubal-api-key",
            "fixture-engineering",
            true
        ),
        Err(PluginError::SecretStateUnknown)
    ));
    assert_eq!(
        native.native.2.load(std::sync::atomic::Ordering::SeqCst),
        reads
    );
    let (request, decision, _) = grant_at(&installer, &original, 2, "configure");
    assert!(matches!(
        service.delete_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            1,
            &request,
            &decision
        ),
        Err(PluginError::SecretStateUnknown)
    ));
    service
        .reconcile_slot(
            "fixture-engineering",
            "secondary-key",
            1,
            &request,
            &decision,
        )
        .unwrap();
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .credential_bundle_revision()
            .unwrap(),
        3
    );
    assert_eq!(
        native.native.1.load(std::sync::atomic::Ordering::SeqCst),
        writes
    );
}

#[test]
fn original_secret_constraints_reject_values_before_native_effects() {
    let schema = serde_json::json!({"type":"object","additionalProperties":false,"required":["dlubal-api-key"],"properties":{
        "dlubal-api-key":{"type":"string","format":"password","writeOnly":true,"minLength":8,"maxLength":16,"pattern":"^[A-Z0-9]+$"}}});
    let (_root, installer, native, service, request, decision) =
        generic_slot_fixture_with_schema(Some(schema));
    for value in [
        b"SHORT".to_vec(),
        vec![b'A'; 17],
        b"lowercasevalue".to_vec(),
    ] {
        assert!(matches!(
            service.set_slot_with_decision(
                "fixture-engineering",
                "dlubal-api-key",
                0,
                &request,
                &decision,
                SecretValue::new(value).unwrap()
            ),
            Err(PluginError::InvalidContract)
        ));
    }
    assert_eq!(native.1.load(std::sync::atomic::Ordering::SeqCst), 0);
    assert_eq!(installer.records().unwrap().revision, 3);
}

#[test]
fn optional_secret_delete_reports_unverified_and_revision_conflicts_are_safe() {
    use transaction_host::agent_contract_validation::decode_private_control;
    let schema = serde_json::json!({"type":"object","additionalProperties":false,"properties":{
        "dlubal-api-key":{"type":"string","format":"password","writeOnly":true}}});
    let (_root, installer, native, service, request, decision) =
        generic_slot_fixture_with_schema(Some(schema));
    let saved = service
        .set_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            0,
            &request,
            &decision,
            SecretValue::new(b"optional-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
    assert!(!saved.required_for_engineering);
    let mut current = serde_json::to_value(&request).unwrap();
    current["expectedRevision"] = serde_json::json!(5);
    current["resource"]["secretRevision"] = serde_json::json!(1);
    let mut granted = serde_json::to_value(&decision).unwrap();
    granted["revision"] = serde_json::json!(5);
    granted["resource"] = current["resource"].clone();
    let current = decode_private_control(&serde_json::to_vec(&current).unwrap()).unwrap();
    let granted = decode_private_control(&serde_json::to_vec(&granted).unwrap()).unwrap();
    let deleted = service
        .delete_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            1,
            &current,
            &granted,
        )
        .unwrap();
    assert!(!deleted.configured && !deleted.required_for_engineering);
    assert_eq!(
        deleted.status,
        transaction_host::types::PluginConnectionStateV1::Unverified
    );
    assert_eq!(deleted.revision, 2);
    let count = native.1.load(std::sync::atomic::Ordering::SeqCst);
    assert!(service
        .delete_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            1,
            &current,
            &granted
        )
        .is_err());
    assert_eq!(native.1.load(std::sync::atomic::Ordering::SeqCst), count);
    assert!(native.0.lock().unwrap().is_empty());
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .slots[0]
            .revision,
        2
    );
}

#[test]
fn test_active_or_unknown_resource_rejects_key_replace_and_delete() {
    use transaction_host::agent_contract_validation::decode_private_control;
    let (_root, installer, native, service, request, granted) = generic_slot_fixture();
    let before = installer.records().unwrap().revision;
    for status in ["busy", "unverifiable"] {
        let mut decision = serde_json::to_value(&granted).unwrap();
        decision["status"] = serde_json::json!(status);
        let decision = decode_private_control(&serde_json::to_vec(&decision).unwrap()).unwrap();
        assert!(service
            .set_slot_with_decision(
                "fixture-engineering",
                "dlubal-api-key",
                0,
                &request,
                &decision,
                SecretValue::new(b"denied-fixture-only".to_vec()).unwrap()
            )
            .is_err());
        assert!(service
            .delete_slot_with_decision(
                "fixture-engineering",
                "dlubal-api-key",
                0,
                &request,
                &decision
            )
            .is_err());
    }
    for mismatch_field in ["operationId", "revision", "threadIds", "resource"] {
        let mut mismatch = serde_json::to_value(&granted).unwrap();
        match mismatch_field {
            "operationId" => {
                mismatch["operationId"] = serde_json::json!(uuid::Uuid::new_v4().to_string())
            }
            "revision" => mismatch["revision"] = serde_json::json!(4),
            "threadIds" => {
                mismatch["threadIds"] = serde_json::json!([uuid::Uuid::new_v4().to_string()])
            }
            _ => mismatch["resource"]["configurationRevision"] = serde_json::json!(2),
        }
        let mismatch = decode_private_control(&serde_json::to_vec(&mismatch).unwrap()).unwrap();
        assert!(service
            .delete_slot_with_decision(
                "fixture-engineering",
                "dlubal-api-key",
                0,
                &request,
                &mismatch
            )
            .is_err());
    }
    let mut malformed = serde_json::to_value(&granted).unwrap();
    malformed["unexpected"] = serde_json::json!(true);
    assert!(decode_private_control::<
        transaction_host::agent_contract_generated::MaintenanceDecisionV1,
    >(&serde_json::to_vec(&malformed).unwrap())
    .is_err());
    let mut mismatch = serde_json::to_value(&granted).unwrap();
    mismatch["resource"]["resourceRevision"] = serde_json::json!(2);
    let mismatch = decode_private_control(&serde_json::to_vec(&mismatch).unwrap()).unwrap();
    assert!(service
        .delete_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            0,
            &request,
            &mismatch
        )
        .is_err());
    assert!(service
        .set_slot(
            "fixture-engineering",
            "dlubal-api-key",
            0,
            SecretValue::new(b"missing-proof-only".to_vec()).unwrap()
        )
        .is_err());
    assert!(service
        .delete_slot("fixture-engineering", "dlubal-api-key", 0)
        .is_err());
    assert_eq!(native.1.load(std::sync::atomic::Ordering::SeqCst), 0);
    assert_eq!(installer.records().unwrap().revision, before);
    assert!(installer
        .configuration("fixture-engineering")
        .unwrap()
        .slots
        .is_empty());
    service
        .set_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            0,
            &request,
            &granted,
            SecretValue::new(b"old-key-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
    let key = native.0.lock().unwrap().clone();
    let writes = native.1.load(std::sync::atomic::Ordering::SeqCst);
    assert!(service
        .delete_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            1,
            &request,
            &granted
        )
        .is_err());
    assert_eq!(*native.0.lock().unwrap(), key);
    assert_eq!(native.1.load(std::sync::atomic::Ordering::SeqCst), writes);
}

#[test]
fn test_late_verification_cannot_validate_new_secret_revision() {
    use transaction_host::agent_contract_validation::decode_private_control;
    let (_root, installer, _native, service, request, decision) = generic_slot_fixture();

    service
        .set_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            0,
            &request,
            &decision,
            SecretValue::new(b"first-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
    let mut verify = serde_json::to_value(&request).unwrap();
    verify["expectedRevision"] = serde_json::json!(5);
    verify["resource"]["secretRevision"] = serde_json::json!(1);
    verify["action"] = serde_json::json!("verify");
    let mut verify_decision = serde_json::to_value(&decision).unwrap();
    verify_decision["revision"] = serde_json::json!(5);
    verify_decision["resource"] = verify["resource"].clone();
    let mut completed = verify.clone();
    completed["observed"] = serde_json::json!("completed");
    let verify_request = decode_private_control(&serde_json::to_vec(&verify).unwrap()).unwrap();
    let verify_decision =
        decode_private_control(&serde_json::to_vec(&verify_decision).unwrap()).unwrap();
    let completed = decode_private_control(&serde_json::to_vec(&completed).unwrap()).unwrap();
    service
        .record_verification(
            "dlubal-api-key",
            &verify_request,
            &verify_decision,
            &completed,
        )
        .unwrap();
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .slots[0]
            .verified_revision,
        Some(1)
    );
    verify["expectedRevision"] = serde_json::json!(6);
    verify["action"] = serde_json::json!("configure");
    let mut replacement_decision = serde_json::to_value(&decision).unwrap();
    replacement_decision["revision"] = serde_json::json!(6);
    replacement_decision["resource"] = verify["resource"].clone();
    let replacement = decode_private_control(&serde_json::to_vec(&verify).unwrap()).unwrap();
    let replacement_decision =
        decode_private_control(&serde_json::to_vec(&replacement_decision).unwrap()).unwrap();
    service
        .set_slot_with_decision(
            "fixture-engineering",
            "dlubal-api-key",
            1,
            &replacement,
            &replacement_decision,
            SecretValue::new(b"second-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
    assert!(service
        .record_verification(
            "dlubal-api-key",
            &verify_request,
            &verify_decision,
            &completed
        )
        .is_err());
    let stored = installer.configuration("fixture-engineering").unwrap();
    assert_eq!(stored.slots[0].revision, 2);
    assert_eq!(stored.slots[0].verified_revision, None);
    assert_eq!(stored.slots[0].verified_resource_revision, None);
}

#[test]
fn test_manual_key_has_no_ini_import_or_environment_fallback() {
    let (root, _installer, native, service, _, _) = generic_slot_fixture();
    fs::write(root.path().join("config.ini"), "api_key=ini-fixture-only").unwrap();
    fs::write(
        root.path().join(".env"),
        "DLUBAL_API_KEY=env-file-fixture-only",
    )
    .unwrap();
    let status = service
        .status(
            "fixture-engineering",
            "dlubal-api-key",
            "fixture-engineering",
            true,
        )
        .unwrap();
    assert!(!status.configured);
    assert_eq!(
        status.status,
        transaction_host::types::PluginConnectionStateV1::MissingSecret
    );
    assert_eq!(native.1.load(std::sync::atomic::Ordering::SeqCst), 0);
    assert!(SecretValue::new(vec![b'a'; 4097]).is_err());
    assert!(SecretValue::new(b"control\nfixture".to_vec()).is_err());
}

#[test]
fn test_save_returns_stored_unverified() {
    use desktop_core::plugins::host::types::PluginConnectionStateV1;
    let (_root, installer, native, service, request, decision) = generic_slot_fixture();
    let saved = service.set_slot_with_decision(
        "fixture-engineering",
        "dlubal-api-key",
        0,
        &request,
        &decision,
        SecretValue::new(b"manual-fixture-only".to_vec()).unwrap(),
    );
    assert!(
        saved.is_ok(),
        "matching typed granted fixture must allow native save: {:?}",
        saved.err()
    );
    let status = service
        .status(
            "fixture-engineering",
            "dlubal-api-key",
            "fixture-engineering",
            true,
        )
        .unwrap();
    assert_eq!(status.status, PluginConnectionStateV1::StoredUnverified);
    assert!(status.configured);
    assert_eq!(status.revision, 1);
    let saved = service.set_slot(
        "fixture-engineering",
        "dlubal-api-key",
        1,
        SecretValue::new(b"blocked-fixture-only".to_vec()).unwrap(),
    );
    assert!(
        saved.is_err(),
        "without a maintenance proof replacement is blocked"
    );
    let stored = installer.configuration("fixture-engineering").unwrap();
    assert_eq!(stored.slots[0].revision, 1);
    assert_eq!(stored.slots[0].verified_revision, None);
    assert_eq!(native.0.lock().unwrap().len(), 1);
    assert!(!serde_json::to_string(&stored)
        .unwrap()
        .contains("manual-fixture-only"));
}

#[test]
fn retained_secret_presence_is_not_inferred_from_revision() {
    let root = tempfile::tempdir().unwrap();
    let installer = Arc::new(Installer::open(root.path()).unwrap());
    let (verified, bytes) = fixtures::signed_archive();
    let archive = root.path().join("download.zip");
    fs::write(&archive, bytes).unwrap();
    let connector = format!("ci_{}", "9".repeat(32));
    installer
        .install(
            &archive,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    let store = Arc::new(Store::default());
    store
        .write(
            &connector,
            &SecretValue::new(b"retained-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
    let service = SecretService::new(installer.clone(), store.clone());
    assert!(
        service.read_for_start(&connector).is_ok(),
        "actual retained presence survives a zero bookkeeping revision"
    );
    store.delete(&connector).unwrap();
    installer
        .update_record(&connector, |r| {
            r.secret_revision = 5;
            Ok(())
        })
        .unwrap();
    assert!(matches!(
        service.read_for_start(&connector),
        Err(PluginError::MissingSecret)
    ));
}

#[test]
fn same_connector_v2_replacement_reconciles_retained_key_without_plaintext() {
    use desktop_core::plugins::host::installer::PackageInstallOperationContext;
    let root = tempfile::tempdir().unwrap();
    let installer = Arc::new(Installer::open(root.path()).unwrap());
    let (legacy, bytes) = fixtures::signed_archive();
    let archive = root.path().join("legacy.zip");
    fs::write(&archive, bytes).unwrap();
    let connector = format!("ci_{}", "8".repeat(32));
    installer
        .install(
            &archive,
            &legacy,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    let store = Arc::new(Store::default());
    let service = SecretService::new(installer.clone(), store.clone());
    service
        .save(
            &connector,
            0,
            &SecretValue::new(b"retained-v2-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
    let (verified, bytes, trusted_root, _, _) =
        transactions::signed_package(false, false, "dlubal-rfem", true, "0.2.0");
    let installed = installer
        .install_package(
            &verified,
            &bytes,
            &PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &connector,
                expected_revision: installer.records().unwrap().revision,
                accepted_at: 10,
                trusted_plugin_root: &trusted_root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    assert!(installed.enabled && installed.software_identity.is_none());
    assert!(installer.records().unwrap().installations.is_empty());
    assert!(service.configured(&connector).unwrap());
    assert!(
        !serde_json::to_string(&installer.package_records().unwrap())
            .unwrap()
            .contains("retained-v2-fixture-only")
    );
    store.delete(&connector).unwrap();
    assert!(!service.configured(&connector).unwrap());
    assert!(installer.package_records().unwrap()[0].enabled);
    assert!(service
        .configured(&format!("ci_{}", "f".repeat(32)))
        .is_err());
}

#[test]
fn owned_reference_survives_uninstall_and_different_connector_reinstall() {
    let root = tempfile::tempdir().unwrap();
    let installer = Arc::new(Installer::open(root.path()).unwrap());
    let (verified, bytes) = fixtures::signed_archive();
    let archive = root.path().join("legacy.zip");
    fs::write(&archive, bytes).unwrap();
    let old = format!("ci_{}", "6".repeat(32));
    installer
        .install(
            &archive,
            &verified,
            &old,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    let native = Arc::new(Store::default());
    let legacy = SecretService::new(installer.clone(), native.clone());
    legacy
        .save(
            &old,
            0,
            &SecretValue::new(b"retained-owner-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
    let before =
        serde_json::to_value(installer.configuration("dlubal-rfem").unwrap().slots).unwrap();
    installer
        .uninstall(&old, installer.records().unwrap().revision, false)
        .unwrap();
    assert_eq!(
        serde_json::to_value(installer.configuration("dlubal-rfem").unwrap().slots).unwrap(),
        before
    );
    let (verified, bytes, trusted_root, _, _) =
        transactions::signed_package(false, false, "dlubal-rfem", true, "0.2.0");
    let new = format!("ci_{}", "5".repeat(32));
    installer
        .install_package(
            &verified,
            &bytes,
            &transaction_host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &new,
                expected_revision: installer.records().unwrap().revision,
                accepted_at: 10,
                trusted_plugin_root: &trusted_root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let host = transaction_host::secrets::SecretStore::new(installer.clone(), native.clone());
    assert!(
        host.status("dlubal-rfem", "dlubal-api-key", "dlubal-rfem", true)
            .unwrap()
            .configured
    );
    assert_eq!(
        serde_json::to_value(installer.configuration("dlubal-rfem").unwrap().slots).unwrap(),
        before
    );
    assert!(native.0.lock().unwrap().contains_key(&old));
    assert!(!native.0.lock().unwrap().contains_key(&new));
}

#[test]
fn target_and_secret_validation_are_fixed_and_private() {
    let connector = format!("ci_{}", "1".repeat(32));
    assert_eq!(
        credential_target(&connector).unwrap(),
        format!("plugin-runtime/connector/{connector}/field/dlubal-api-key")
    );
    assert!(credential_target("../other").is_err());
    assert!(SecretValue::new(vec![]).is_err());
    assert!(SecretValue::new(b"a\nb".to_vec()).is_err());
}

#[test]
fn manual_credential_revision_replace_and_delete_preserve_public_boundary() {
    let root = tempfile::tempdir().unwrap();
    let installer = Arc::new(Installer::open(root.path()).unwrap());
    let (verified, bytes) = fixtures::signed_archive();
    let archive = root.path().join("download.zip");
    fs::write(&archive, bytes).unwrap();
    let connector = format!("ci_{}", "2".repeat(32));
    installer
        .install(
            &archive,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    let service = SecretService::new(installer.clone(), Arc::new(Store::default()));
    let secret = SecretValue::new(b"manual-test-key-only".to_vec()).unwrap();
    assert_eq!(service.save(&connector, 0, &secret).unwrap(), 1);
    assert_eq!(
        service.read_for_start(&connector).unwrap().expose(),
        secret.expose()
    );
    assert_eq!(
        service.save(&connector, 0, &secret).unwrap_err(),
        PluginError::RevisionConflict
    );
    assert!(!serde_json::to_string(&installer.records().unwrap())
        .unwrap()
        .contains("manual-test-key-only"));
    assert_eq!(service.delete(&connector, 1).unwrap(), 2);
    assert_eq!(
        service.read_for_start(&connector).err().unwrap(),
        PluginError::MissingSecret
    );
}

#[test]
fn interrupted_native_write_fences_start_until_explicit_replacement() {
    let root = tempfile::tempdir().unwrap();
    let installer = Arc::new(Installer::open(root.path()).unwrap());
    let (verified, bytes) = fixtures::signed_archive();
    let archive = root.path().join("download.zip");
    fs::write(&archive, bytes).unwrap();
    let connector = format!("ci_{}", "3".repeat(32));
    installer
        .install(
            &archive,
            &verified,
            &connector,
            "si_fixture",
            &AtomicBool::new(false),
        )
        .unwrap();
    let service = SecretService::new(installer.clone(), Arc::new(Store::default()));
    installer
        .update_record(&connector, |record| {
            record.pending_secret_revision = Some(1);
            Ok(())
        })
        .unwrap();
    assert_eq!(
        service.read_for_start(&connector).err().unwrap(),
        PluginError::SecretStateUnknown
    );
    assert_eq!(
        service
            .save(
                &connector,
                0,
                &SecretValue::new(b"replacement".to_vec()).unwrap()
            )
            .unwrap(),
        1
    );
    assert!(service.read_for_start(&connector).is_ok());
}

#[cfg(windows)]
#[test]
#[ignore = "writes only a unique test-owned native Credential Manager target"]
fn native_credential_manager_roundtrip_and_exact_cleanup() {
    use desktop_core::plugins::dlubal_rfem::secrets::WindowsCredentialStore;
    let store = WindowsCredentialStore::new().unwrap();
    let connector = format!("ci_{}", uuid::Uuid::new_v4().simple());
    assert!(store.read(&connector).unwrap().is_none());
    struct Cleanup<'a>(&'a WindowsCredentialStore, &'a str);
    impl Drop for Cleanup<'_> {
        fn drop(&mut self) {
            self.0.delete(self.1).expect("delete test-owned target");
        }
    }
    {
        let _cleanup = Cleanup(&store, &connector);
        let secret = SecretValue::new(b"credential-manager-test-only".to_vec()).unwrap();
        store.write(&connector, &secret).unwrap();
        assert_eq!(
            store.read(&connector).unwrap().unwrap().expose(),
            secret.expose()
        );
        store
            .write(
                &connector,
                &SecretValue::new(b"replacement-test-only".to_vec()).unwrap(),
            )
            .unwrap();
        assert_eq!(
            store.read(&connector).unwrap().unwrap().expose(),
            b"replacement-test-only"
        );
    }
    assert!(store.read(&connector).unwrap().is_none());
}

struct RetainedPurgeFixture {
    root: tempfile::TempDir,
    installer: Arc<Installer>,
    native: Arc<Store>,
    trust: transaction_host::trust::PublisherTrust,
    operation: uuid::Uuid,
    revision: u64,
}

fn acknowledged_purge_fixture() -> RetainedPurgeFixture {
    let (root, installer, native, service, original, _) = two_slot_fixture();
    for (field, bundle) in [("dlubal-api-key", 0), ("secondary-key", 1)] {
        let (request, decision, _) = grant_at(&installer, &original, bundle, "configure");
        service
            .set_slot_with_decision(
                "fixture-engineering",
                field,
                0,
                &request,
                &decision,
                SecretValue::new(b"purge-fixture-only".to_vec()).unwrap(),
            )
            .unwrap();
    }
    let (_, _, _, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", true, "0.1.0");
    let (request, finish, _) = grant_at(&installer, &original, 2, "uninstall");
    let operation = uuid::Uuid::parse_str(
        serde_json::to_value(&request).unwrap()["operationId"]
            .as_str()
            .unwrap(),
    )
    .unwrap();
    let revision = installer.records().unwrap().revision;
    installer
        .prepare_package_uninstall("fixture-engineering", revision, operation, &trust)
        .unwrap();
    installer
        .commit_package_uninstall(operation, revision, &trust)
        .unwrap();
    installer
        .acknowledge_package_uninstall(operation, &request, &finish, &trust)
        .unwrap();
    RetainedPurgeFixture {
        root,
        installer,
        native,
        trust,
        operation,
        revision: revision + 1,
    }
}

struct InterruptedDeleteStore {
    inner: Arc<Store>,
    deletes: std::sync::atomic::AtomicU64,
    fail_after_delete: u64,
}
impl PluginSecretStore for InterruptedDeleteStore {
    fn read(&self, target: &str) -> Result<Option<SecretValue>, PluginError> {
        self.inner.read(target)
    }
    fn write(&self, _: &str, _: &SecretValue) -> Result<(), PluginError> {
        unreachable!()
    }
    fn delete(&self, target: &str) -> Result<(), PluginError> {
        self.inner.delete(target)?;
        let count = self
            .deletes
            .fetch_add(1, std::sync::atomic::Ordering::SeqCst)
            + 1;
        if count == self.fail_after_delete {
            Err(PluginError::StorageUnavailable)
        } else {
            Ok(())
        }
    }
    fn read_target(&self, target: &str) -> Result<Option<SecretValue>, PluginError> {
        self.read(target)
    }
    fn delete_target(&self, target: &str) -> Result<(), PluginError> {
        self.delete(target)
    }
}

#[test]
fn retained_purge_partial_delete_keeps_configuration_blocks_reinstall_and_retries_absence() {
    let f = acknowledged_purge_fixture();
    let fault = InterruptedDeleteStore {
        inner: f.native.clone(),
        deletes: 0.into(),
        fail_after_delete: 1,
    };
    assert_eq!(
        f.installer
            .purge_retained_package(f.operation, f.revision, &f.trust, &fault)
            .err(),
        Some(PluginError::SecretStateUnknown)
    );
    assert_eq!(f.native.0.lock().unwrap().len(), 1);
    assert_eq!(
        f.installer
            .configuration("fixture-engineering")
            .unwrap()
            .revision,
        1
    );
    let (verified, bytes, raw, _, _) =
        transactions::signed_package(false, false, "fixture-engineering", true, "0.1.0");
    let reinstall = f.installer.install_package(
        &verified,
        &bytes,
        &transaction_host::installer::PackageInstallOperationContext {
            cancelled: &AtomicBool::new(false),
            operation_id: uuid::Uuid::new_v4(),
            connector_id: &format!("ci_{}", "7".repeat(32)),
            expected_revision: f.revision,
            accepted_at: 11,
            trusted_plugin_root: &raw,
            report_stage: |_| {},
        },
    );
    assert_eq!(reinstall.err(), Some(PluginError::SecretStateUnknown));
    assert!(f
        .installer
        .purge_retained_package(f.operation, f.revision + 1, &f.trust, &fault)
        .is_err());
    assert_eq!(fault.deletes.load(std::sync::atomic::Ordering::SeqCst), 1);
    assert!(f
        .installer
        .purge_retained_package(f.operation, f.revision, &f.trust, &fault)
        .unwrap()
        .purge_completed());
    assert!(f.native.0.lock().unwrap().is_empty());
    assert_eq!(
        fault.deletes.load(std::sync::atomic::Ordering::SeqCst),
        2,
        "absent interrupted slot must not be deleted again"
    );
}

#[test]
fn retained_purge_old_journal_rejects_same_version_reinstall_without_native_calls() {
    let f = acknowledged_purge_fixture();
    let (verified, bytes, raw, _, _) =
        transactions::signed_package(false, false, "fixture-engineering", true, "0.1.0");
    f.installer
        .install_package(
            &verified,
            &bytes,
            &transaction_host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "7".repeat(32)),
                expected_revision: f.revision,
                accepted_at: 11,
                trusted_plugin_root: &raw,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let changes = f.native.1.load(std::sync::atomic::Ordering::SeqCst);
    let reads = f.native.2.load(std::sync::atomic::Ordering::SeqCst);
    for revision in [f.revision, f.revision + 1] {
        assert_eq!(
            f.installer
                .purge_retained_package(f.operation, revision, &f.trust, f.native.as_ref())
                .err(),
            Some(PluginError::RevisionConflict)
        );
    }
    assert_eq!(
        f.native.1.load(std::sync::atomic::Ordering::SeqCst),
        changes
    );
    assert_eq!(f.native.2.load(std::sync::atomic::Ordering::SeqCst), reads);
    assert_eq!(f.native.0.lock().unwrap().len(), 2);
}

#[test]
fn retained_purge_recovers_config_commit_terminal_append_window_without_redeleting() {
    for before_commit in [true, false] {
        let f = acknowledged_purge_fixture();
        f.installer
            .purge_retained_package(f.operation, f.revision, &f.trust, f.native.as_ref())
            .unwrap();
        let log = f
            .root
            .path()
            .join("journals")
            .join(format!("{}.jsonl", f.operation));
        let content = fs::read_to_string(&log).unwrap();
        let lines: Vec<_> = content.lines().collect();
        fs::write(&log, format!("{}\n", lines[..lines.len() - 1].join("\n"))).unwrap();
        if before_commit {
            let path = f.root.path().join("installations.jsonl");
            let content = fs::read_to_string(&path).unwrap();
            let lines: Vec<_> = content.lines().collect();
            fs::write(path, format!("{}\n", lines[..lines.len() - 1].join("\n"))).unwrap();
        }
        let changes = f.native.1.load(std::sync::atomic::Ordering::SeqCst);
        drop(f.installer);
        let reopened = Installer::open(f.root.path()).unwrap();
        reopened.recover().unwrap();
        assert!(reopened
            .purge_retained_package(f.operation, f.revision, &f.trust, f.native.as_ref())
            .unwrap()
            .purge_completed());
        assert_eq!(
            f.native.1.load(std::sync::atomic::Ordering::SeqCst),
            changes
        );
        assert_eq!(
            reopened
                .configuration("fixture-engineering")
                .unwrap()
                .revision,
            0
        );
    }
}

#[test]
fn retained_purge_stale_revision_and_slot_definition_mismatch_do_not_touch_native_store() {
    use transaction_host::trust::{canonical_bytes, sha256};
    let f = acknowledged_purge_fixture();
    let reads = f.native.2.load(std::sync::atomic::Ordering::SeqCst);
    let changes = f.native.1.load(std::sync::atomic::Ordering::SeqCst);
    assert_eq!(
        f.installer
            .purge_retained_package(f.operation, f.revision - 1, &f.trust, f.native.as_ref())
            .err(),
        Some(PluginError::RevisionConflict)
    );
    // Corrupt local metadata with an internally well-formed but unsigned field/reference.
    // Local checksums cannot authorize a slot omitted by the retained publisher-signed root.
    let store_log = f.root.path().join("installations.jsonl");
    let content = fs::read_to_string(&store_log).unwrap();
    let mut store: serde_json::Value =
        serde_json::from_str(content.lines().last().unwrap()).unwrap();
    store["payload"]["configurations"][0]["slots"][0]["fieldId"] =
        serde_json::json!("undeclared-key");
    store["payload"]["configurations"][0]["slots"][0]["reference"] =
        serde_json::json!({"kind":"ownedConnector","reference":format!("ci_{}", "7".repeat(32))});
    store["payload"]["configurations"][0]["slots"][0]["ownedPackageId"] =
        serde_json::json!("fixture-engineering");
    store["payloadSha256"] =
        serde_json::json!(sha256(&canonical_bytes(&store["payload"]).unwrap()));
    let mut bytes = canonical_bytes(&store).unwrap();
    bytes.push(b'\n');
    use std::io::Write;
    fs::OpenOptions::new()
        .append(true)
        .open(&store_log)
        .unwrap()
        .write_all(&bytes)
        .unwrap();
    let journal_log = f
        .root
        .path()
        .join("journals")
        .join(format!("{}.jsonl", f.operation));
    let content = fs::read_to_string(&journal_log).unwrap();
    let mut journal: serde_json::Value =
        serde_json::from_str(content.lines().last().unwrap()).unwrap();
    journal["payload"]["configuration"] = store["payload"]["configurations"][0].clone();
    journal["payload"]["committedStoreDigest"] =
        serde_json::json!(sha256(&canonical_bytes(&store["payload"]).unwrap()));
    journal["payloadSha256"] =
        serde_json::json!(sha256(&canonical_bytes(&journal["payload"]).unwrap()));
    let mut bytes = canonical_bytes(&journal).unwrap();
    bytes.push(b'\n');
    fs::OpenOptions::new()
        .append(true)
        .open(&journal_log)
        .unwrap()
        .write_all(&bytes)
        .unwrap();
    assert_eq!(
        f.installer
            .purge_retained_package(f.operation, f.revision, &f.trust, f.native.as_ref())
            .err(),
        Some(PluginError::Tampered)
    );
    assert_eq!(f.native.2.load(std::sync::atomic::Ordering::SeqCst), reads);
    assert_eq!(
        f.native.1.load(std::sync::atomic::Ordering::SeqCst),
        changes
    );
}

struct UnknownReadStore;
impl PluginSecretStore for UnknownReadStore {
    fn read(&self, _: &str) -> Result<Option<SecretValue>, PluginError> {
        Err(PluginError::StorageUnavailable)
    }
    fn read_target(&self, target: &str) -> Result<Option<SecretValue>, PluginError> {
        self.read(target)
    }
    fn write(&self, _: &str, _: &SecretValue) -> Result<(), PluginError> {
        panic!("unknown state must not write")
    }
    fn delete(&self, _: &str) -> Result<(), PluginError> {
        panic!("unknown state must not delete")
    }
    fn delete_target(&self, target: &str) -> Result<(), PluginError> {
        self.delete(target)
    }
}

#[test]
fn retained_purge_unknown_native_read_keeps_configuration_and_evidence() {
    let f = acknowledged_purge_fixture();
    assert_eq!(
        f.installer
            .purge_retained_package(f.operation, f.revision, &f.trust, &UnknownReadStore)
            .err(),
        Some(PluginError::SecretStateUnknown)
    );
    assert_eq!(
        f.installer
            .configuration("fixture-engineering")
            .unwrap()
            .revision,
        1
    );
    assert_eq!(f.native.0.lock().unwrap().len(), 2);
    let retained = f
        .installer
        .retained_package_uninstall("fixture-engineering", &f.trust)
        .unwrap()
        .unwrap();
    assert!(retained.maintenance_acknowledged());
    assert!(!retained.purge_completed());
    assert!(f
        .installer
        .purge_retained_package(f.operation, f.revision, &f.trust, f.native.as_ref())
        .unwrap()
        .purge_completed());
}

fn assert_unprepared_package_uninstall_can_settle(saved_configuration: bool) {
    use transaction_host::agent_contract_validation::decode_private_control;
    let root = tempfile::tempdir().unwrap();
    let installer = Installer::open(root.path()).unwrap();
    let (verified, bytes, raw, trust, _) =
        transactions::signed_package(false, false, "fixture-engineering", true, "0.1.0");
    installer
        .install_package(
            &verified,
            &bytes,
            &transaction_host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "7".repeat(32)),
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &raw,
                report_stage: |_| {},
            },
        )
        .unwrap();
    if saved_configuration {
        installer
            .save_configuration(
                "fixture-engineering",
                2,
                0,
                &serde_json::json!({"type":"object","additionalProperties":false,"properties":{}}),
                serde_json::json!({}),
            )
            .unwrap();
    }
    let configuration_revision = u64::from(saved_configuration);
    let operation = uuid::Uuid::new_v4();
    let revision = installer.records().unwrap().revision;
    let resource = serde_json::json!({
        "identity":{"sourceIdentity":"github:XIAOYUGAN666/opendesign-plugins","packageId":"fixture-engineering"},
        "pluginVersion":"0.1.0","artifactVariantId":"windows-x86_64-fixture-engineering-1",
        "providerBuildId":verified.manifest().provider_build_id,"toolCatalogDigest":verified.manifest().tool_catalog_digest,
        "configurationRevision":configuration_revision,"resourceRevision":0,"secretRevision":0});
    let request = decode_private_control(&serde_json::to_vec(&serde_json::json!({"operationId":operation,"resource":resource,"expectedRevision":revision,"action":"uninstall"})).unwrap()).unwrap();
    let finish = decode_private_control(&serde_json::to_vec(&serde_json::json!({"operationId":operation,"resource":resource,"revision":revision,"status":"granted","threadIds":[]})).unwrap()).unwrap();
    installer
        .prepare_package_uninstall("fixture-engineering", revision, operation, &trust)
        .unwrap();
    installer
        .commit_package_uninstall(operation, revision, &trust)
        .unwrap();
    let acknowledged = installer
        .acknowledge_package_uninstall(operation, &request, &finish, &trust)
        .expect(
            "missing Key/software must not require a prepared resource before uninstall settlement",
        );
    assert!(acknowledged.maintenance_acknowledged());
    let native = Store::default();
    assert!(installer
        .purge_retained_package(operation, revision + 1, &trust, &native)
        .unwrap()
        .purge_completed());
    assert_eq!(native.1.load(std::sync::atomic::Ordering::SeqCst), 0);
    assert_eq!(
        installer
            .configuration("fixture-engineering")
            .unwrap()
            .revision,
        0
    );
}

#[test]
fn retained_purge_metadata_configuration_zero_and_resource_zero_can_settle() {
    assert_unprepared_package_uninstall_can_settle(false);
}

#[test]
fn retained_purge_saved_configuration_one_and_resource_zero_can_settle() {
    assert_unprepared_package_uninstall_can_settle(true);
}
