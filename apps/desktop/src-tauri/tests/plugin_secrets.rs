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
struct Store(Mutex<BTreeMap<String, Vec<u8>>>);
impl PluginSecretStore for Store {
    fn read(&self, connector: &str) -> Result<Option<SecretValue>, PluginError> {
        self.0
            .lock()
            .unwrap()
            .get(connector)
            .cloned()
            .map(SecretValue::new)
            .transpose()
    }
    fn write(&self, connector: &str, value: &SecretValue) -> Result<(), PluginError> {
        self.0
            .lock()
            .unwrap()
            .insert(connector.into(), value.expose().to_vec());
        Ok(())
    }
    fn delete(&self, connector: &str) -> Result<(), PluginError> {
        self.0.lock().unwrap().remove(connector);
        Ok(())
    }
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
