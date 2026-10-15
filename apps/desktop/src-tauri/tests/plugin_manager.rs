use desktop_core::plugins::{
    host::types::PluginError,
    manager::{PluginLifecycleHintV1, PluginManager},
};

#[tokio::test]
async fn manager_exposes_durable_initial_state_and_validates_mutations() {
    let root = tempfile::tempdir().unwrap();
    let manager = PluginManager::open(root.path()).unwrap();

    let plugin = manager.get_legacy("dlubal-rfem").unwrap();
    assert_eq!(plugin.schema_version, 1);
    assert_eq!(plugin.generation, None);
    assert_eq!(plugin.revision, 1);
    let rfem_initial = serde_json::to_value(&plugin).unwrap();
    assert_eq!(rfem_initial["detail"]["kind"], "dlubalRfem");
    assert_eq!(rfem_initial["detail"]["installationState"], "notInstalled");
    assert_eq!(rfem_initial["detail"]["processState"], "stopped");
    assert_eq!(rfem_initial["detail"]["attachmentState"], "detached");

    let list = manager.list_legacy().unwrap();
    assert_eq!(
        list.iter()
            .map(|plugin| plugin.package_id.as_str())
            .collect::<Vec<_>>(),
        ["dlubal-rfem", "rhino"]
    );
    let rhino = manager.get_legacy("rhino").unwrap();
    assert_eq!(rhino.display_name, "Rhino");
    let public_rhino = serde_json::to_string(&rhino).unwrap();
    let rhino_json: serde_json::Value = serde_json::from_str(&public_rhino).unwrap();
    assert_eq!(rhino_json["detail"]["kind"], "rhino");
    assert_eq!(rhino_json["detail"]["installationState"], "notInstalled");
    assert!(rhino_json["detail"].get("credentialConfigured").is_none());
    assert!(rhino_json["detail"].get("detectedSoftware").is_none());
    assert!(!public_rhino.contains("Yak.exe"));
    assert!(!public_rhino.contains("Rhino.exe"));
    assert!(!public_rhino.contains(":\\"));

    let rfem_json = serde_json::to_value(manager.get_legacy("dlubal-rfem").unwrap()).unwrap();
    assert_eq!(rfem_json["detail"]["kind"], "dlubalRfem");
    assert!(rfem_json["detail"].get("credentialConfigured").is_some());
    assert_eq!(
        manager.get_legacy("not-registered").unwrap_err(),
        PluginError::InvalidContract
    );

    let hint = PluginLifecycleHintV1::from(&rhino);
    let hint_json = serde_json::to_value(hint).unwrap();
    assert_eq!(hint_json["packageId"], "rhino");
    assert_eq!(hint_json["revision"], rhino.revision);
    for forbidden in ["token", "port", "url", "path", "processId", "pid"] {
        assert!(hint_json.get(forbidden).is_none(), "{forbidden}");
    }

    assert_eq!(
        manager
            .install("unknown", "si_invalid", 1)
            .await
            .unwrap_err(),
        PluginError::InvalidContract
    );
    assert_eq!(
        manager
            .install("dlubal-rfem", "si_invalid", 0)
            .await
            .unwrap_err(),
        PluginError::RevisionConflict
    );
    assert_eq!(
        manager
            .stop(&format!("ci_{}", "a".repeat(32)), 1, false)
            .await
            .unwrap_err(),
        PluginError::InvalidContract
    );
    assert_eq!(
        manager.get_operation(uuid::Uuid::new_v4()).unwrap_err(),
        PluginError::InvalidContract
    );
}

#[test]
fn plugin_presentation_is_host_owned_for_both_packages() {
    let root = tempfile::tempdir().unwrap();
    let manager = PluginManager::open(root.path()).unwrap();
    let rfem = serde_json::to_value(manager.get_legacy("dlubal-rfem").unwrap()).unwrap();
    let rhino = serde_json::to_value(manager.get_legacy("rhino").unwrap()).unwrap();

    assert_eq!(rfem["presentation"]["iconKey"], "dlubalRfem");
    assert_eq!(rhino["presentation"]["iconKey"], "rhino");
    for plugin in [&rfem, &rhino] {
        assert!(plugin["presentation"]["summary"]
            .as_str()
            .is_some_and(|value| !value.is_empty()));
        assert!(plugin["presentation"]["overview"]
            .as_array()
            .is_some_and(|value| !value.is_empty()));
        assert_eq!(plugin["presentation"]["links"], serde_json::json!([]));
    }
}

#[tokio::test]
async fn install_request_ids_replay_the_same_result_and_reject_changed_payloads() {
    let root = tempfile::tempdir().unwrap();
    let manager = PluginManager::open(root.path()).unwrap();
    let request_id = uuid::Uuid::new_v4();

    let first = manager
        .install_package("not-registered", None, 1, request_id)
        .await
        .unwrap_err();
    assert_eq!(first, PluginError::InvalidContract);
    assert_eq!(
        manager
            .install_package("not-registered", None, 1, request_id)
            .await
            .unwrap_err(),
        first
    );
    assert_eq!(
        manager
            .install_package("rhino", None, 1, request_id)
            .await
            .unwrap_err(),
        PluginError::RevisionConflict
    );
}

#[path = "fixtures/plugins/mod.rs"]
mod fixtures;
mod generic_tests {
    use super::fixtures;
    use desktop_core::plugins::host::{
        marketplace::{
            marketplace_signing_bytes, MarketplaceClient, OfficialSourceV1, MARKET_PATH,
            OFFICIAL_REPOSITORY, SNAPSHOT_PATH,
        },
        trust::{canonical_bytes, sha256, PublisherScope, PublisherTrust},
        types::{PluginError, SignedMarketplaceV1, StableViewFileV1, StableViewInventoryV1},
    };
    use desktop_core::plugins::{host::catalog::SignedReleaseV1, manager::PluginManager};
    use ed25519_dalek::{Signer, SigningKey};
    use std::collections::{BTreeMap, BTreeSet};
    const COMMIT: &str = "1111111111111111111111111111111111111111";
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
        let root =
            std::fs::read(fixtures::unified::fixture_source_root().join("plugin.json")).unwrap();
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
            (
                "configuration.schema.json".into(),
                br#"{"type":"object","additionalProperties":false,"properties":{}}"#.to_vec(),
            ),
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
    fn generic_view_rehydrates_operation_identity_from_the_existing_registry() {
        use desktop_core::plugins::operation::{
            OperationRegistry, OperationTarget, PluginOperationV3,
        };
        use std::sync::{atomic::AtomicBool, Arc};
        let root = tempfile::tempdir().unwrap();
        let mut market = MarketplaceClient::open(root.path(), trust()).unwrap();
        let (_, files) = fixture();
        market
            .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
            .unwrap();
        let registry = OperationRegistry::open(root.path()).unwrap();
        let operation_id = uuid::Uuid::new_v4();
        let operation: PluginOperationV3 = serde_json::from_value(serde_json::json!({
            "schemaVersion":3,"operationId":operation_id,"packageId":"fixture-engineering",
            "kind":"install","state":"succeeded","stage":"completed","revision":2,
            "bytesCompleted":null,"bytesTotal":null,"cancelRequested":false,"canCancel":false,
            "startedAtMs":1,"updatedAtMs":2,"error":null
        }))
        .unwrap();
        registry
            .create(
                operation,
                OperationTarget {
                    release_sequence: 1,
                    plugin_version: semver::Version::new(0, 1, 0),
                    archive_digest: format!("sha256:{}", "a".repeat(64)),
                    request_id: None,
                    expected_revision: None,
                    software_identity: None,
                },
                Arc::new(AtomicBool::new(false)),
            )
            .unwrap();
        drop(registry);
        drop(market);
        for _ in 0..2 {
            let mut market = MarketplaceClient::open(root.path(), trust()).unwrap();
            let (_, files) = fixture();
            market
                .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
                .unwrap();
            let manager = PluginManager::open_with_market(root.path(), market).unwrap();
            let view = serde_json::to_value(manager.get("fixture-engineering").unwrap()).unwrap();
            assert_eq!(view["operationId"], operation_id.to_string());
            let operation = manager.get_operation(operation_id).unwrap();
            assert_eq!(view["operationId"], operation.operation_id);
            assert_eq!(view["packageId"], operation.package_id);
        }
    }

    #[tokio::test]
    async fn unknown_name_uses_verified_root_for_lookup_presentation_and_supported_routine_admission(
    ) {
        let root = tempfile::tempdir().unwrap();
        let mut market = MarketplaceClient::open(root.path(), trust()).unwrap();
        let (_, files) = fixture();
        market
            .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
            .unwrap();
        let manager = PluginManager::open_with_market(root.path(), market).unwrap();
        let view = manager.get("fixture-engineering").unwrap();
        assert_eq!(manager.list().unwrap().len(), 1);
        assert_eq!(view.package_id, "fixture-engineering");
        assert_eq!(view.presentation.name, "fixture-engineering");
        assert_eq!(view.presentation.author.as_deref(), Some("OpenDesign team"));
        assert_eq!(view.presentation.version.as_deref(), Some("0.1.0"));
        assert_eq!(view.presentation.category, "Engineering Design");
        assert_eq!(
            view.installation_state,
            desktop_core::plugins::manager::PluginInstallationStateV1::NotInstalled
        );
        assert!(!view.enabled && !view.mcp_ready && !view.engineering_ready);
        assert_eq!(
            view.connection_settings.state,
            desktop_core::plugins::host::types::PluginConnectionStateV1::Unverified
        );
        let request = desktop_core::plugins::commands::InstallPluginRequestV3 {
            package_id: "fixture-engineering".into(),
            expected_revision: view.revision,
            request_id: uuid::Uuid::new_v4(),
        };
        let admission = manager.prepare_generic_install(&request, 150).unwrap();
        assert_eq!(admission.manifest().package_id, "fixture-engineering");
        assert_eq!(
            manager
                .get("fixture-engineering")
                .unwrap()
                .installation_state,
            view.installation_state
        );
        assert_eq!(
            manager
                .get_configuration("fixture-engineering")
                .unwrap()
                .revision,
            0
        );
        assert_eq!(
            manager
                .prepare_generic_install(&request, 200)
                .err()
                .unwrap(),
            PluginError::ReleaseExpired
        );
        let mut changed = request;
        changed.expected_revision += 1;
        assert_eq!(
            manager
                .prepare_generic_install(&changed, 150)
                .err()
                .unwrap(),
            PluginError::RevisionConflict
        );
        let ordinary = desktop_core::plugins::commands::SetPluginConfigurationRequestV1 {
            package_id: "fixture-engineering".into(),
            expected_revision: view.revision,
            request_id: uuid::Uuid::new_v4(),
            values: serde_json::json!({}),
        };
        assert_eq!(
            manager.set_configuration(ordinary).await.unwrap_err(),
            PluginError::UnsupportedOperation
        );
        let verify = desktop_core::plugins::commands::VerifyPluginConnectionRequestV1 {
            package_id: "fixture-engineering".into(),
            expected_revision: view.revision,
            request_id: uuid::Uuid::new_v4(),
        };
        assert_eq!(
            manager.verify_connection(verify).await.unwrap_err(),
            PluginError::UnsupportedOperation
        );
        let public = serde_json::to_string(&manager.get("fixture-engineering").unwrap()).unwrap();
        for forbidden in [
            "python.exe",
            "managed_bootstrap",
            "configuration.schema.json",
            "https://github.com",
        ] {
            assert!(!public.contains(forbidden));
        }
    }

    fn secret_manager(required: bool) -> (tempfile::TempDir, std::sync::Arc<PluginManager>) {
        let root = tempfile::tempdir().unwrap();
        let (mut envelope, mut files) = fixture();
        let root_path = "published/fixture-engineering/plugin.json";
        let mut manifest: serde_json::Value = serde_json::from_slice(&files[root_path]).unwrap();
        manifest["extensions"]["io.github.xiaoyugan666.native"]["secretSlots"] =
            serde_json::json!([{ "fieldId":"api_key", "componentId":"fixture-engineering" }]);
        files.insert(root_path.into(), serde_json::to_vec(&manifest).unwrap());
        files.insert(
            "published/fixture-engineering/configuration.schema.json".into(),
            serde_json::to_vec(&serde_json::json!({
                "type":"object", "additionalProperties":false, "required": if required { vec!["api_key"] } else { vec![] },
                "properties":{"api_key":{"type":"string", "format":"password", "writeOnly":true}}
            }))
            .unwrap(),
        );
        for file in &mut envelope.views[0].files {
            let bytes = &files[&format!("published/fixture-engineering/{}", file.path)];
            file.byte_length = bytes.len() as u64;
            file.sha256 = sha256(bytes);
        }
        seal(&mut envelope, &mut files);
        let mut market = MarketplaceClient::open(root.path(), trust()).unwrap();
        market
            .refresh_tree(&OfficialSourceV1::approved(), COMMIT, files, 150)
            .unwrap();
        let manager = PluginManager::open_with_market(root.path(), market).unwrap();
        (root, manager)
    }

    #[test]
    fn optional_secret_without_saved_fact_is_unverified_not_missing_required_secret() {
        let (_root, manager) = secret_manager(false);
        let view = manager.get("fixture-engineering").unwrap();
        assert_eq!(
            view.connection_settings.state,
            desktop_core::plugins::host::types::PluginConnectionStateV1::Unverified
        );
        assert!(!view.connection_settings.secret_slots[0].required_for_engineering);
        assert_eq!(
            view.connection_settings.secret_slots[0].status,
            desktop_core::plugins::host::types::PluginConnectionStateV1::Unverified
        );
    }

    #[tokio::test]
    async fn required_secret_status_is_write_only_and_never_claims_saved_or_ready() {
        use desktop_core::plugins::commands::*;
        use desktop_core::plugins::host::types::{PluginConnectionStateV1, SecretSlotStatusV1};
        let (root, manager) = secret_manager(true);
        let view = manager.get("fixture-engineering").unwrap();
        assert_eq!(
            view.connection_settings.state,
            PluginConnectionStateV1::MissingSecret
        );
        assert!(view.error.is_none());
        let slot = &view.connection_settings.secret_slots[0];
        assert!(slot.required_for_engineering);
        assert!(!slot.configured && !view.engineering_ready && !view.mcp_ready);
        assert_eq!(slot.revision, 0);
        let mut serialized = serde_json::to_value(slot).unwrap();
        assert!(serialized.get("value").is_none());
        serialized["value"] = serde_json::json!("client-secret");
        assert!(serde_json::from_value::<SecretSlotStatusV1>(serialized).is_err());
        // An explicit Host-state contract fixture keeps missing Key distinct from failure.
        let mut installed = view.clone();
        installed.enabled = true;
        installed.installation_state =
            desktop_core::plugins::manager::PluginInstallationStateV1::Installed;
        assert!(installed.enabled && installed.error.is_none() && !installed.engineering_ready);
        let revision = view.revision;
        let fresh = || uuid::Uuid::new_v4();
        assert_eq!(
            manager
                .set_enabled(SetPluginEnabledRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: revision,
                    request_id: fresh(),
                    enabled: true
                })
                .await
                .unwrap_err(),
            PluginError::UnsupportedOperation
        );
        assert_eq!(
            manager
                .set_secret_generic(SetPluginSecretRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: revision,
                    request_id: fresh(),
                    field_id: "api_key".into(),
                    value: "transient-secret".into()
                })
                .await
                .unwrap_err(),
            PluginError::AgentUnavailable
        );
        assert_eq!(
            manager
                .delete_secret_generic(DeletePluginSecretRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: revision,
                    request_id: fresh(),
                    field_id: "api_key".into()
                })
                .await
                .unwrap_err(),
            PluginError::AgentUnavailable
        );
        assert_eq!(
            manager
                .set_configuration(SetPluginConfigurationRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: revision,
                    request_id: fresh(),
                    values: serde_json::json!({"api_key":"forbidden"})
                })
                .await
                .unwrap_err(),
            PluginError::InvalidContract
        );
        assert_eq!(
            manager
                .update_generic(
                    UpdatePluginRequestV1 {
                        package_id: "fixture-engineering".into(),
                        expected_revision: revision,
                        request_id: fresh()
                    },
                    150
                )
                .await
                .unwrap_err(),
            PluginError::InvalidContract // Marketplace-only fixture is not installed.
        );
        assert_eq!(
            manager
                .uninstall_generic(UninstallPluginRequestV2 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: revision,
                    request_id: fresh()
                })
                .await
                .unwrap_err(),
            PluginError::AgentUnavailable // A removal needs its authority, never a preview.
        );
        assert_eq!(
            manager
                .purge_generic(PurgePluginRequestV1 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: revision,
                    request_id: fresh()
                })
                .await
                .unwrap_err(),
            PluginError::InvalidContract // No completed uninstall journal exists.
        );
        assert_eq!(
            manager
                .retry_generic(RetryPluginRequestV2 {
                    package_id: "fixture-engineering".into(),
                    expected_revision: revision,
                    request_id: fresh()
                })
                .await
                .unwrap_err(),
            PluginError::UnsupportedOperation
        );
        assert_eq!(
            manager
                .get_configuration("fixture-engineering")
                .unwrap()
                .revision,
            0
        );
        assert!(!manager.get("fixture-engineering").unwrap().enabled);
        let unchanged = manager.get("fixture-engineering").unwrap();
        assert_eq!(
            unchanged.connection_settings.state,
            PluginConnectionStateV1::MissingSecret
        );
        assert_eq!(unchanged.connection_settings.secret_slots[0].revision, 0);
        assert!(!unchanged.connection_settings.secret_slots[0].configured);
        assert_eq!(
            std::fs::read_dir(root.path().join("operations"))
                .unwrap()
                .count(),
            0
        );
    }
}
