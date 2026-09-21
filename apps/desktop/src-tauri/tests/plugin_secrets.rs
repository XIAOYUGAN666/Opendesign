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
