use crate::plugins::rhino::lifecycle::LifecyclePhase;
// Included inside generic_package_transaction_tests: real installed candidate,
// test-only trust/software/Yak/control-pipe evidence, never a real Rhino session.

#[tokio::test]
async fn empty_worker_reset_republishes_current_host_and_skills_without_task_replay() {
    use crate::skills::{agent_connection::AgentSkillClient, package_publisher::PackageSkillPublisher};
    use tokio::io::AsyncWriteExt;
    let (directory, manager, verified, bytes, root) =
        setup_package_with_skill(false, "fixture-engineering", false, true);
    manager.installer.install_package(&verified, &bytes,
        &super::super::host::installer::PackageInstallOperationContext {
            cancelled: &AtomicBool::new(false), operation_id: uuid::Uuid::new_v4(),
            connector_id: &format!("ci_{}", "5".repeat(32)), expected_revision: 1,
            accepted_at: 10, trusted_plugin_root: &root, report_stage: |_| {},
        }).unwrap();
    let skills = Arc::new(PackageSkillPublisher::default());
    install_fixture_skill_package(&manager, directory.path());
    skills.bind_plugins(&manager).unwrap();
    manager.bind_skills(&skills).unwrap();
    let (mut child, mut stdin, endpoint) =
        super::process_test_fixture::live_control_agent_endpoint(&manager).await;
    let token = "host-live-control-fixture-0123456789abcdef";
    skills.synchronize_bootstrap(AgentSkillClient::new(&endpoint, token.into()).unwrap()).await.unwrap();
    manager.publish_snapshot().await.unwrap();
    let accepted = manager.published_revision.load(Ordering::Acquire);
    assert!(accepted > 0);
    let client = reqwest::Client::builder().no_proxy().build().unwrap();
    let state_url = format!("{endpoint}/_fixture/runtime-state");
    let initial: serde_json::Value = client.get(&state_url).bearer_auth(token)
        .send().await.unwrap().json().await.unwrap();
    assert_eq!(initial["skills"]["skills"].as_array().unwrap().len(), 2);

    stdin.write_all(b"r").await.unwrap();
    stdin.flush().await.unwrap();
    tokio::time::timeout(std::time::Duration::from_secs(5), async {
        loop {
            let state: serde_json::Value = client.get(&state_url).bearer_auth(token)
                .send().await.unwrap().json().await.unwrap();
            if state["plugins"]["hostGeneration"].is_null() {
                assert_eq!(state["plugins"]["revision"], 0);
                assert!(state["skills"]["hostGeneration"].is_null());
                break;
            }
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
    }).await.unwrap();
    // Change current desired inventory after reset. Recovering an old frozen
    // publication would retain the plugin skill and fail the final assertions.
    manager.installer.set_package_enabled("fixture-engineering",
        manager.installer.records().unwrap().revision, false, &*manager.market).unwrap();
    let recovery = manager.publish_snapshot().await;
    let restored: serde_json::Value = client.get(&state_url).bearer_auth(token)
        .send().await.unwrap().json().await.unwrap();
    drop(stdin);
    tokio::time::timeout(std::time::Duration::from_secs(8), child.wait()).await.unwrap().unwrap();

    recovery.expect("an exact empty-worker proof permits a fresh current publication");
    assert_eq!(restored["plugins"]["hostGeneration"], manager.host_generation);
    assert!(restored["plugins"]["revision"].as_u64().unwrap() > accepted);
    assert_eq!(restored["skills"]["hostGeneration"], skills.host_snapshot().unwrap().host_generation.as_str());
    let entries = restored["skills"]["skills"].as_array().unwrap();
    assert_eq!(entries.len(), 1);
    assert!(entries[0]["id"].as_str().unwrap().ends_with("--fixture"));
    assert_eq!(restored["logicalScopes"], 0);
    assert!(manager.owned_managed.lock().unwrap().is_empty());
    assert!(manager.package_maintenance.lock().unwrap().is_empty());
}

#[tokio::test]
async fn committed_install_retry_finishes_original_operation_without_native_replay() {
    for native in [false, true] {
        let (directory, manager, verified, bytes, root, runner) = if native {
            let (d, m, v, b, r, runner) = setup_rhino_native();
            (d, m, v, b, r, Some(runner))
        } else {
            let (d, m, v, b, r) = setup(false);
            (d, m, v, b, r, None)
        };
        let package_id = if native {
            "rhino"
        } else {
            "fixture-engineering"
        };
        let request = super::super::commands::InstallPluginRequestV3 {
            package_id: package_id.into(),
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
        if native {
            show_rhino_software(&directory, &manager);
        }
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        let activated = manager
            .activate_generic_native(&operation.operation_id, package_id)
            .await;
        if let Err(error) = activated {
            manager.shutdown().await;
            drop(stdin);
            child.wait().await.unwrap();
            panic!("fixture must activate once before injected reconciliation failure: {error:?}");
        }
        manager
            .update_operation(&operation.operation_id, true, |value| {
                value.stage = PluginOperationStageV2::Reconciling;
            })
            .unwrap();
        manager
            .finish_generic_install(
                &operation.operation_id,
                Err(PluginError::AttachmentRejected),
            )
            .unwrap();
        let before = manager.installer.package_records().unwrap().remove(0);
        let original_agent = manager.agent.write().await.take();
        let refused = manager
            .retry_generic(super::super::commands::RetryPluginRequestV2 {
                package_id: package_id.into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
            })
            .await;
        let still_failed = manager.operations.get(&operation.operation_id).unwrap();
        *manager.agent.write().await = original_agent;
        let retried = manager
            .retry_generic(super::super::commands::RetryPluginRequestV2 {
                package_id: package_id.into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
            })
            .await;
        let original = manager.operations.get(&operation.operation_id).unwrap();
        let after = manager.installer.package_records().unwrap().remove(0);
        manager.shutdown().await;
        drop(stdin);
        child.wait().await.unwrap();
        assert_eq!(refused.unwrap_err(), PluginError::AgentUnavailable);
        assert_eq!(still_failed.state, PluginOperationStateV2::Failed);
        assert!(retried.is_ok(), "explicit retry failed: {retried:?}");
        assert_eq!(original.state, PluginOperationStateV2::Succeeded);
        assert_eq!(original.stage, PluginOperationStageV2::Completed);
        if let Some(runner) = runner {
            assert_eq!(runner.installs.load(Ordering::SeqCst), 1);
        }
        assert_eq!(before.archive_digest, after.archive_digest);
        assert_eq!(before.connector_instance_id, after.connector_instance_id);
        assert_eq!(
            retried.unwrap().operation_id.as_deref(),
            Some(operation.operation_id.as_str())
        );
    }
}

#[tokio::test]
async fn completed_uninstall_allows_same_release_reinstall_with_new_connector() {
    let mut fixture = ReplacementFixture::new_with_live_control(true).await;
    fixture
        .candidate
        .take()
        .unwrap()
        .stop(std::time::Duration::from_secs(3))
        .await
        .unwrap();
    fixture.candidate =
        Some(super::super::host::runtime::shutdown_tests::owned_native_fixture(2, false).await);
    fixture.finish().await.unwrap();
    let result = async {
        let manager = &fixture.manager;
        let previous = manager.installer.package_records()?.remove(0);
        let mut exhausted = super::super::host::runtime::ProviderRetry::default();
        for now in [0, 1, 3, 7, 15, 45] {
            exhausted.failed(
                PluginError::ProviderStartFailed,
                std::time::Duration::from_secs(now),
                0,
            );
        }
        manager
            .provider_retries
            .lock()
            .unwrap()
            .insert(previous.release.package_id.clone(), exhausted);
        // The cold observation coexists with the matching currently-owned R2.
        // This is an injected policy fact, not a real engineering idle proof.
        let cold = Arc::new(Mutex::new(ColdResourceObservation {
            native_lease_generation: None,
            publication: manager.snapshot_publish.clone(),
            resource: manager.installed_resource(&previous)?,
            generation: previous.generation,
            candidate: None,
            terminal: Some(super::super::host::runtime::ProviderExecutionViewV1 {
                generation: previous.generation,
                sequence: 1,
                state: super::super::host::runtime::ExecutionState::Idle,
            }),
            maintenance_operation: None,
            pending_completion: None,
        }));
        manager
            .cold_observations
            .lock()
            .unwrap()
            .insert(previous.connector_instance_id.clone(), cold);
        let operation = manager
            .uninstall_generic(super::super::commands::UninstallPluginRequestV2 {
                package_id: "fixture-engineering".into(),
                expected_revision: manager.installer.records()?.revision,
                request_id: uuid::Uuid::new_v4(),
            })
            .await?;
        let terminal = tokio::time::timeout(std::time::Duration::from_secs(30), async {
            loop {
                let current = manager.operations.get(&operation.operation_id)?;
                if matches!(
                    current.state,
                    PluginOperationStateV2::Succeeded | PluginOperationStateV2::Failed
                ) {
                    return Ok::<_, PluginError>(current);
                }
                tokio::time::sleep(std::time::Duration::from_millis(10)).await;
            }
        })
        .await
        .unwrap()?;
        assert_eq!(
            terminal.state,
            PluginOperationStateV2::Succeeded,
            "{:?}",
            terminal.error
        );
        assert!(manager.installer.package_records()?.is_empty());
        assert!(manager.owned_managed.lock().unwrap().is_empty());
        assert!(
            manager
                .provider_retries
                .lock()
                .unwrap()
                .get(&previous.release.package_id)
                .is_none(),
            "only a completed normal uninstall retires the installation's retry budget"
        );
        let (_unused, _unused_manager, verified, bytes, root) = setup(false);
        let connector = format!("ci_{}", uuid::Uuid::new_v4().simple());
        let record = manager.installer.install_package(
            &verified,
            &bytes,
            &super::super::host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &connector,
                expected_revision: manager.installer.records()?.revision,
                accepted_at: 10,
                trusted_plugin_root: &root,
                report_stage: |_| {},
            },
        )?;
        assert_eq!(record.generation, 0);
        assert_ne!(
            record.connector_instance_id,
            fixture.old.descriptor.connector_instance_id.as_str()
        );
        manager.publish_snapshot().await?;
        let activation = manager
            .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "activate")
            .await?;
        assert!(
            activation.cold_observation.is_none(),
            "new installation must not borrow the removed connector's cold owner"
        );
        let previous_cold = manager
            .cold_observations
            .lock()
            .unwrap()
            .get(&previous.connector_instance_id)
            .unwrap()
            .clone();
        assert!(previous_cold.lock().await.maintenance_operation.is_none());
        let published = manager.publish_snapshot().await;
        if published.is_ok() {
            activation.finish("compensated").await?;
        }
        published
    }
    .await;
    fixture.cleanup().await;
    assert!(
        result.is_ok(),
        "same-release reinstall must not republish retired generation: {result:?}"
    );
}

#[tokio::test]
async fn unchanged_configuration_reconnects_publish_unique_resources_and_allow_uninstall() {
    use super::super::host::{
        agent_contract_validation::decode_private_control, runtime::shutdown_tests,
    };
    let mut fixture = ReplacementFixture::new_with_live_control(true).await;
    fixture
        .candidate
        .take()
        .unwrap()
        .stop(std::time::Duration::from_secs(3))
        .await
        .unwrap();
    fixture.candidate = Some(shutdown_tests::owned_native_fixture(2, false).await);
    fixture.finish().await.unwrap();
    let result = async {
        let manager = &fixture.manager;
        for generation in [3, 4] {
            let grant = manager
                .acquire_resource_maintenance(
                    "fixture-engineering",
                    uuid::Uuid::new_v4(),
                    "configure",
                )
                .await?;
            let mut descriptor = serde_json::to_value(&fixture.target).unwrap();
            descriptor["generation"] = serde_json::json!(generation);
            descriptor["url"] =
                serde_json::json!(format!("http://127.0.0.1:{}/mcp", 8764 + generation));
            let target = decode_private_control(&serde_json::to_vec(&descriptor).unwrap()).unwrap();
            let mut candidate = Some(shutdown_tests::owned_native_fixture(generation, false).await);
            let prepared = manager
                .finalize_prepared_resource(
                    &grant,
                    (manager.installer.records()?.revision, &fixture.desired),
                    (target, &fixture.software),
                    &mut candidate,
                    None,
                )
                .await;
            if let Some(candidate) = candidate {
                candidate.stop(std::time::Duration::from_secs(3)).await?;
            }
            let descriptor = prepared?;
            assert_eq!(descriptor.generation.get(), generation);
            assert_eq!(
                serde_json::to_value(&descriptor).unwrap()["resourceRevision"],
                2
            );
        }
        // A later ordinary configuration change must retain the latest R2 proof,
        // without publishing both R2's retired generations under the same key.
        let desired = manager.installer.save_configuration(
            "fixture-engineering",
            manager.installer.records()?.revision,
            2,
            &serde_json::json!({"type":"object","additionalProperties":false,"properties":{}}),
            serde_json::json!({}),
        )?;
        let grant = manager
            .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "configure")
            .await?;
        let mut descriptor = serde_json::to_value(&fixture.target).unwrap();
        descriptor["generation"] = serde_json::json!(5);
        descriptor["configurationRevision"] = serde_json::json!(3);
        descriptor["resourceRevision"] = serde_json::json!(3);
        descriptor["url"] = serde_json::json!("http://127.0.0.1:8769/mcp");
        let target = decode_private_control(&serde_json::to_vec(&descriptor).unwrap()).unwrap();
        let mut candidate = Some(shutdown_tests::owned_native_fixture(5, false).await);
        let prepared = manager
            .finalize_prepared_resource(
                &grant,
                (manager.installer.records()?.revision, &desired),
                (target, &fixture.software),
                &mut candidate,
                None,
            )
            .await;
        if let Some(candidate) = candidate {
            candidate.stop(std::time::Duration::from_secs(3)).await?;
        }
        prepared?;
        let current = manager
            .owned_managed
            .lock()
            .unwrap()
            .values()
            .next()
            .unwrap()
            .clone();
        // Local protected-stop evidence remains intact for every retired process.
        let retired = current.retired.lock().unwrap().clone();
        assert_eq!(retired.len(), 4);
        assert!(retired
            .iter()
            .all(|terminal| !terminal.operation_id.is_nil()
                && terminal.view.sequence > 0
                && terminal.view.state == super::super::host::runtime::ExecutionState::Idle));
        let operation = manager
            .uninstall_generic(super::super::commands::UninstallPluginRequestV2 {
                package_id: "fixture-engineering".into(),
                expected_revision: manager.installer.records()?.revision,
                request_id: uuid::Uuid::new_v4(),
            })
            .await?;
        let terminal = tokio::time::timeout(std::time::Duration::from_secs(30), async {
            loop {
                let current = manager.operations.get(&operation.operation_id)?;
                if matches!(
                    current.state,
                    PluginOperationStateV2::Succeeded | PluginOperationStateV2::Failed
                ) {
                    return Ok::<_, PluginError>(current);
                }
                tokio::time::sleep(std::time::Duration::from_millis(10)).await;
            }
        })
        .await
        .unwrap()?;
        assert_eq!(
            terminal.state,
            PluginOperationStateV2::Succeeded,
            "{:?}",
            terminal.error
        );
        Ok::<_, PluginError>(())
    }
    .await;
    fixture.cleanup().await;
    assert!(
        result.is_ok(),
        "same-resource physical reconnect must retain unique wire observations: {result:?}"
    );
}

#[tokio::test]
async fn current_unknown_observation_is_not_replaced_by_retired_same_resource_idle() {
    let mut fixture = ReplacementFixture::new().await;
    fixture.finish().await.unwrap();
    let manager = &fixture.manager;
    let current = manager
        .owned_managed
        .lock()
        .unwrap()
        .values()
        .next()
        .unwrap()
        .clone();
    let mut descriptor = serde_json::to_value(&current.descriptor).unwrap();
    descriptor["generation"] = serde_json::json!(1);
    current.retired.lock().unwrap().push(TerminalResource {
        descriptor: super::super::host::agent_contract_validation::decode_private_control(
            &serde_json::to_vec(&descriptor).unwrap(),
        )
        .unwrap(),
        view: super::super::host::runtime::ProviderExecutionViewV1 {
            generation: 1,
            sequence: 1,
            state: super::super::host::runtime::ExecutionState::Idle,
        },
        operation_id: uuid::Uuid::new_v4(),
    });
    let published = manager.publish_snapshot().await;
    let snapshot = fixture
        .captured
        .lock()
        .unwrap()
        .iter()
        .rev()
        .find(|value| value.get("executionObservations").is_some())
        .cloned()
        .unwrap();
    let observations = snapshot["executionObservations"]
        .as_array()
        .unwrap()
        .clone();
    let retained_count = current.retired.lock().unwrap().len();
    fixture.cleanup().await;
    published.unwrap();
    assert_eq!(retained_count, 2);
    assert_eq!(observations.len(), 2);
    let current = observations
        .iter()
        .find(|value| value["resource"]["resourceRevision"] == 2)
        .unwrap();
    assert_eq!(current["generation"], 2);
    assert_eq!(current["state"], "unknown");
    let previous = observations
        .iter()
        .find(|value| value["resource"]["resourceRevision"] == 1)
        .unwrap();
    assert_eq!(previous["generation"], 1);
    assert_eq!(previous["state"], "idle");
}

// A control publication commits before its reply is lost. No Provider, vendor
// API, maintenance grant or engineering operation is involved in this fixture.
#[tokio::test]
async fn lost_snapshot_ack_recovers_exact_publication_before_new_revision() {
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    for (committed, expired) in [(true, false), (true, true), (false, false)] {
        let (_directory, manager, _record, _owned) = managed_connection_policy_fixture(None);
        let host = manager.host_generation.clone();
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
        let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
        let snapshots = Arc::new(StdMutex::new(Vec::<serde_json::Value>::new()));
        let captured = snapshots.clone();
        let server = tokio::spawn(async move {
            let mut revision = 0;
            for _ in 0..24 {
                let (mut stream, _) = listener.accept().await.unwrap();
                let mut bytes = Vec::new();
                let (method, path, start, length) = loop {
                    let mut block = [0_u8; 4096];
                    let count = stream.read(&mut block).await.unwrap();
                    if count == 0 {
                        return;
                    }
                    bytes.extend_from_slice(&block[..count]);
                    assert!(bytes.len() <= 1024 * 1024);
                    if let Some(end) = bytes.windows(4).position(|v| v == b"\r\n\r\n") {
                        let header = String::from_utf8_lossy(&bytes[..end]);
                        let method = header
                            .lines()
                            .next()
                            .unwrap()
                            .split_whitespace()
                            .next()
                            .unwrap()
                            .to_owned();
                        let path = header
                            .lines()
                            .next()
                            .unwrap()
                            .split_whitespace()
                            .nth(1)
                            .unwrap()
                            .to_owned();
                        let length = header
                            .lines()
                            .find_map(|line| {
                                line.to_ascii_lowercase()
                                    .strip_prefix("content-length:")
                                    .map(|v| v.trim().parse::<usize>().unwrap())
                            })
                            .unwrap_or(0);
                        break (method, path, end + 4, length);
                    }
                };
                assert!(length <= 1024 * 1024);
                while bytes.len() < start + length {
                    let mut block = [0_u8; 4096];
                    let count = stream.read(&mut block).await.unwrap();
                    if count == 0 {
                        return;
                    }
                    bytes.extend_from_slice(&block[..count]);
                }
                let body: serde_json::Value =
                    serde_json::from_slice(&bytes[start..start + length]).unwrap();
                let status_body = |revision, live| {
                    serde_json::json!({"schemaVersion":1,
                    "hostGeneration":host,"revision":revision,"leaseActive":live,"connectors":[]})
                };
                let (code, response) = if path == "/plugin-runtime/host-snapshot" {
                    let count = {
                        let mut values = captured.lock().unwrap();
                        values.push(body.clone());
                        values.len()
                    };
                    if count == 2 {
                        assert_eq!(method, "PUT");
                        if committed {
                            revision = body["revision"].as_u64().unwrap();
                        }
                        // The Agent already committed this revision. Drop only
                        // its response; the Host must retain the exact request.
                        continue;
                    }
                    if count == 3 {
                        assert_eq!(
                            method, "POST",
                            "old observations must never be submitted as another PUT"
                        );
                    } else {
                        assert_eq!(method, "PUT");
                    }
                    if count == 3 && body != captured.lock().unwrap()[1] {
                        (
                            409,
                            serde_json::json!({"error":{"category":"staleRevision"}}),
                        )
                    } else if count == 3 && !committed {
                        (
                            409,
                            serde_json::json!({"error":{"category":"snapshotNotAccepted"}}),
                        )
                    } else {
                        revision = body["revision"].as_u64().unwrap();
                        (200, status_body(revision, !(expired && count == 3)))
                    }
                } else if path == "/plugin-runtime/renew" {
                    if body["revision"].as_u64() != Some(revision) {
                        (
                            409,
                            serde_json::json!({"error":{"category":"staleRevision"}}),
                        )
                    } else if expired && captured.lock().unwrap().len() == 3 {
                        (
                            409,
                            serde_json::json!({"error":{"category":"leaseExpired"}}),
                        )
                    } else {
                        (200, status_body(revision, true))
                    }
                } else {
                    assert!(path.starts_with("/plugin-runtime/installations/"));
                    (200, status_body(revision, true))
                };
                let response = serde_json::to_vec(&response).unwrap();
                stream.write_all(format!("HTTP/1.1 {code} Test\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", response.len()).as_bytes()).await.unwrap();
                stream.write_all(&response).await.unwrap();
            }
        });
        *manager.agent.write().await = Some(Arc::new(
            AgentPluginClient::new(&endpoint, "snapshot-ack-test-0123456789abcdef".into()).unwrap(),
        ));
        manager.publish_snapshot().await.unwrap();
        assert!(manager.publish_snapshot().await.is_err());
        assert_eq!(manager.published_revision.load(Ordering::Acquire), 2);
        manager
            .installer
            .set_package_enabled(
                "fixture-engineering",
                manager.installer.records().unwrap().revision,
                false,
                &*manager.market,
            )
            .unwrap();
        let recovered = manager.publish_snapshot().await;
        server.abort();
        let _ = server.await;
        assert!(recovered.is_ok(), "lost snapshot ACK must recover without accepting arbitrary stale revision: {recovered:?}");
        let values = snapshots.lock().unwrap();
        assert_eq!(values.len(), 4);
        assert_eq!(values[1], values[2], "same frozen control request only");
        assert_eq!(values[3]["revision"], 4);
        assert_eq!(values[3]["installations"][0]["enabled"], false);
        assert_eq!(manager.published_revision.load(Ordering::Acquire), 4);
    }
}

async fn lease_recovery_denial(
    category: &'static str,
) -> (AgentPluginClient, tokio::task::JoinHandle<()>) {
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
    let server = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let mut request = vec![0; 65536];
        let length = stream.read(&mut request).await.unwrap();
        assert!(String::from_utf8_lossy(&request[..length])
            .starts_with("POST /plugin-runtime/renew HTTP/1.1"));
        let body = serde_json::json!({"error":{"category":category}}).to_string();
        stream.write_all(format!("HTTP/1.1 409 Conflict\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}", body.len()).as_bytes()).await.unwrap();
    });
    (
        AgentPluginClient::new(&endpoint, "fixture-control-0123456789abcdef".into()).unwrap(),
        server,
    )
}

#[tokio::test]
async fn lease_recovery_transitions_to_expired_during_preparation_without_repeating_renew() {
    let (_directory, manager, _record, _owned) = managed_connection_policy_fixture(None);
    manager.published_revision.store(1, Ordering::Release);
    let (client, server) = lease_recovery_denial("leaseExpired").await;
    let _publication = manager.snapshot_publish.lock().await;
    let mut renewal = tokio::time::interval(std::time::Duration::from_millis(10));
    let mut live = true;
    let result = tokio::time::timeout(
        std::time::Duration::from_secs(1),
        manager.await_publication_preparation(&client, 1, &mut renewal, &mut live, async {
            tokio::time::sleep(std::time::Duration::from_millis(80)).await;
            Ok(42)
        }),
    )
    .await;
    server.await.unwrap();
    assert_eq!(
        result.unwrap(),
        Ok(42),
        "only the first expired renew may run; another would fail against the closed server"
    );
    assert!(!live);
    assert_eq!(manager.published_revision.load(Ordering::Acquire), 1);
}

#[tokio::test]
async fn lease_recovery_does_not_treat_other_denials_as_expiry() {
    for category in ["staleRevision", "hostRevoked"] {
        let (_directory, manager, record, owned) = managed_connection_policy_fixture(None);
        let owned = Arc::new(owned);
        owned.attached_revision.store(1, Ordering::Release);
        manager
            .owned_managed
            .lock()
            .unwrap()
            .insert(record.connector_instance_id, owned.clone());
        manager.published_revision.store(1, Ordering::Release);
        let (client, server) = lease_recovery_denial(category).await;
        let _publication = manager.snapshot_publish.lock().await;
        let result = manager.renew_publication_liveness(&client, 1).await;
        server.await.unwrap();
        assert_eq!(result, Err(PluginError::AttachmentRejected));
        assert_eq!(manager.published_revision.load(Ordering::Acquire), 1);
        assert_eq!(owned.attached_revision.load(Ordering::Acquire), 0);
    }
}

#[tokio::test]
async fn expired_publication_recovers_exact_live_owner_without_new_generation() {
    let fixture = ReplacementFixture::new_with_live_control(true).await;
    let manager = fixture.manager.clone();
    let before_revision = manager.published_revision.load(Ordering::Acquire);
    let before = serde_json::to_value(&fixture.old.descriptor).unwrap();
    tokio::time::sleep(std::time::Duration::from_secs(31)).await;
    let client = manager.agent.read().await.clone().unwrap();
    let expired = client
        .renew_liveness(&manager.host_generation, before_revision)
        .await;
    assert_eq!(
        expired,
        Ok(super::super::host::agent_connection::LeaseRenewal::Expired)
    );
    let result = manager.publish_snapshot().await;
    let revision = manager.published_revision.load(Ordering::Acquire);
    let same_owner = manager
        .owned_managed
        .lock()
        .unwrap()
        .values()
        .any(|owned| Arc::ptr_eq(owned, &fixture.old));
    let same_descriptor = serde_json::to_value(&fixture.old.descriptor).unwrap() == before;
    let alive = fixture
        .old
        .process
        .lock()
        .await
        .as_mut()
        .unwrap()
        .is_running()
        .unwrap();
    fixture.cleanup().await;
    assert!(
        result.is_ok(),
        "fully verified same-owner publication must recover expiry: {result:?}"
    );
    assert!(revision > before_revision);
    assert!(
        same_owner && same_descriptor && alive,
        "recovery must preserve the exact real process owner"
    );
}

#[tokio::test]
async fn connection_observation_reuses_the_accepted_inventory_without_rescanning() {
    let mut fixture = ReplacementFixture::new_with_live_control(true).await;
    let manager = &fixture.manager;
    let scans = manager.installer.inventory_scans.load(Ordering::Relaxed);
    let generation = fixture.old.descriptor.generation;
    manager.publish_connection_snapshot().await.unwrap();
    assert_eq!(manager.installer.inventory_scans.load(Ordering::Relaxed), scans,
        "a connection observation must not repeat installation inventory validation");
    assert_eq!(fixture.old.descriptor.generation, generation);
    manager.publish_snapshot().await.unwrap();
    assert!(manager.installer.inventory_scans.load(Ordering::Relaxed) > scans,
        "installation publication must retain its full artifact validation");
    fixture.finish().await.unwrap();
}

#[tokio::test]
async fn connection_refresh_does_not_rescan_or_readmit_an_unpublished_owner() {
    let mut fixture = ReplacementFixture::new_with_live_control(true).await;
    let manager = &fixture.manager;
    manager.accepted_snapshot.lock().unwrap().as_mut().unwrap().connectors.clear();
    let scans = manager.installer.inventory_scans.load(Ordering::Relaxed);
    manager.publish_connection_snapshot().await.unwrap();
    assert_eq!(manager.installer.inventory_scans.load(Ordering::Relaxed), scans);
    assert!(manager.accepted_snapshot.lock().unwrap().as_ref().unwrap().connectors.is_empty());
    fixture.finish().await.unwrap();
}

#[tokio::test]
async fn expired_publication_preparation_does_not_renew_the_dead_revision() {
    let (_directory, manager, _record, _owned) = managed_connection_policy_fixture(None);
    manager.published_revision.store(1, Ordering::Release);
    let client = AgentPluginClient::new(
        "http://127.0.0.1:1",
        "fixture-control-0123456789abcdef".into(),
    )
    .unwrap();
    let _publication = manager.snapshot_publish.lock().await;
    let mut renewal = PluginManager::publication_renewal();
    let mut live = false;
    let result = manager
        .await_publication_preparation(&client, 1, &mut renewal, &mut live, async {
            tokio::task::spawn_blocking(|| {
                std::thread::sleep(std::time::Duration::from_secs(12));
                Ok(42)
            })
            .await
            .map_err(|_| PluginError::StorageUnavailable)?
        })
        .await;
    assert_eq!(
        result,
        Ok(42),
        "expired recovery must finish read-only work without reviving the old lease"
    );
    assert_eq!(
        manager.published_revision.load(Ordering::Acquire),
        1,
        "no ACK means no accepted revision change"
    );
}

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
        connection_publication_revision: AtomicU64::new(0),
        diagnostic_status: StdMutex::new(None),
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
                    &*fixture.manager.market.trust().unwrap(),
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
            connection_publication_revision: AtomicU64::new(0),
            diagnostic_status: StdMutex::new(None),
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
    let (_directory, mut manager, record, owned) = managed_connection_policy_fixture(Some(true));
    use super::super::host::secrets::{
        slot_reference, CredentialReference, CredentialValue, PluginSecretStore,
    };
    let credentials = Arc::new(VerifyFixtureCredentials::default());
    Arc::get_mut(&mut manager).unwrap().packages.credentials = credentials.clone();
    let package = record.release.package_id.as_str();
    let configuration = manager.installer.configuration(package).unwrap();
    let reference = slot_reference(&configuration.source_identity, package, "dlubal-api-key");
    let CredentialReference::StableSlot(target) = &reference;
    credentials
        .write_target(
            target,
            &CredentialValue::new(b"presence-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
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
                        reference: reference.clone(),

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

// Presence is a current native-store fact, never the cached verification result.
fn externally_changed_credential_fixture() -> (
    tempfile::TempDir,
    Arc<PluginManager>,
    super::super::host::installer::InstallationRecordV2,
    OwnedManagedResource,
    Arc<VerifyFixtureCredentials>,
) {
    use super::super::host::secrets::{
        slot_reference, CredentialReference, CredentialSlotRecord, CredentialValue,
        PluginSecretStore,
    };
    let (directory, mut manager, record, owned) = managed_connection_policy_fixture(Some(true));
    let credentials = Arc::new(VerifyFixtureCredentials::default());
    Arc::get_mut(&mut manager).unwrap().packages.credentials = credentials.clone();
    let configuration = manager.installer.configuration("dlubal-rfem").unwrap();
    let reference = slot_reference(
        &configuration.source_identity,
        "dlubal-rfem",
        "dlubal-api-key",
    );
    let CredentialReference::StableSlot(target) = &reference;
    credentials
        .write_target(
            target,
            &CredentialValue::new(b"presence-fixture-only".to_vec()).unwrap(),
        )
        .unwrap();
    manager
        .installer
        .mutate_configuration(
            "dlubal-rfem",
            manager.installer.records().unwrap().revision,
            1,
            |configuration, persist| {
                configuration.slots.push(CredentialSlotRecord {
                    field_id: "dlubal-api-key".into(),
                    reference: reference.clone(),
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
    *owned.verified.lock().unwrap() = Some(VerifiedConnection {
        generation: 1,
        configuration_revision: 1,
        resource_revision: 1,
        secret_revision: 1,
    });
    assert!(manager
        .managed_connection_verified(&record, &owned)
        .unwrap());
    (directory, manager, record, owned, credentials)
}

#[test]
fn external_secret_removal_invalidates_readiness_without_releasing_the_resource() {
    let (_directory, manager, record, owned, credentials) = externally_changed_credential_fixture();
    let before = manager.installer.records().unwrap().revision;
    credentials.0.lock().unwrap().clear();
    assert!(
        !manager
            .get_configuration("dlubal-rfem")
            .unwrap()
            .secret_slots[0]
            .configured
    );
    assert!(!manager
        .managed_connection_verified(&record, &owned)
        .unwrap());
    assert!(
        owned.verified.lock().unwrap().is_some(),
        "absence must not erase the owned authentication/settlement evidence"
    );
    assert!(owned.process.try_lock().unwrap().is_none());
    assert_eq!(manager.installer.records().unwrap().revision, before);
}

#[test]
fn external_secret_removal_is_missing_in_the_next_agent_publication() {
    let (_directory, manager, record, _owned, credentials) =
        externally_changed_credential_fixture();
    credentials.0.lock().unwrap().clear();
    let publication = PluginManager::installed_submission_from(
        &manager.installer,
        &manager.market,
        &record,
        manager.packages.credentials.as_ref(),
    )
    .unwrap();
    let publication = serde_json::to_value(publication).unwrap();
    assert_eq!(
        publication["configuration"]["secretSlots"][0]["configured"],
        false
    );
    assert_eq!(
        publication["configuration"]["secretSlots"][0]["status"],
        "missingSecret"
    );
    assert_eq!(
        publication["secretRevision"], 1,
        "presence query must not fabricate an epoch"
    );
}

#[test]
fn unreadable_credentials_cannot_leave_new_run_publication_configured() {
    use super::super::host::secrets::{CredentialValue, PluginSecretStore};
    struct Unreadable;
    impl PluginSecretStore for Unreadable {
        fn read_target(&self, _: &str) -> Result<Option<CredentialValue>, PluginError> {
            Err(PluginError::SecretStoreUnavailable)
        }
        fn write_target(&self, _: &str, _: &CredentialValue) -> Result<(), PluginError> {
            panic!("projection must not write")
        }
        fn delete_target(&self, _: &str) -> Result<(), PluginError> {
            panic!("projection must not delete")
        }
    }
    let (_directory, mut manager, record, owned, _credentials) =
        externally_changed_credential_fixture();
    Arc::get_mut(&mut manager).unwrap().packages.credentials = Arc::new(Unreadable);
    assert!(matches!(
        manager.managed_connection_verified(&record, &owned),
        Err(PluginError::SecretStoreUnavailable)
    ));
    let publication = PluginManager::installed_submission_from(
        &manager.installer,
        &manager.market,
        &record,
        manager.packages.credentials.as_ref(),
    )
    .unwrap();
    let publication = serde_json::to_value(publication).unwrap();
    assert_eq!(
        publication["configuration"]["secretSlots"][0]["configured"],
        false
    );
    assert_eq!(
        publication["configuration"]["secretSlots"][0]["status"], "unverified",
        "unreadable is not evidence of a missing or invalid Key"
    );
    assert!(owned.verified.lock().unwrap().is_some());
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
                let (session, client) = installed_rhino_native_peer(&manager, &record)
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
                            .observe_rhino_native_peer(
                                &record,
                                session,
                                RhinoSessionActivityGuard::enter(
                                    &manager.rhino_session_active,
                                    &manager.rhino_session_changed,
                                ),
                            )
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
        serde_json::json!({"schemaVersion":2,"kind":"bridgeReady","previousSessionState":"quiescent","generation":2,"port":45001,"capabilityDigest":release.capability_digest}),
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
        fn read_target(&self, _: &str) -> Result<Option<CredentialValue>, PluginError> {
            self.reads.fetch_add(1, Ordering::SeqCst);
            Ok(None)
        }

        fn write_target(
            &self,
            target: &str,
            value: &crate::plugins::host::secrets::CredentialValue,
        ) -> Result<(), crate::plugins::host::types::PluginError> {
            self.write(target, value)
        }
        fn delete_target(
            &self,
            target: &str,
        ) -> Result<(), crate::plugins::host::types::PluginError> {
            self.delete(target)
        }
    }
    impl EmptyFixtureCredentials {
        fn write(&self, _: &str, _: &CredentialValue) -> Result<(), PluginError> {
            self.writes.fetch_add(1, Ordering::SeqCst);
            Err(PluginError::UnsupportedOperation)
        }
        fn delete(&self, _: &str) -> Result<(), PluginError> {
            self.writes.fetch_add(1, Ordering::SeqCst);
            Err(PluginError::UnsupportedOperation)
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
    owner.packages.credentials = credentials.clone();
    owner.packages.dlubal_rfem = Arc::new(dlubal_rfem::SoftwareDetector::new([0; 32]));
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
        .verify_package_record(&record, &*manager.market.trust().unwrap())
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
    assert_eq!(credentials.writes.load(Ordering::SeqCst), 0);
    manager.shutdown().await;
}

#[derive(Default)]
struct VerifyFixtureCredentials(StdMutex<BTreeMap<String, Vec<u8>>>);
impl super::super::host::secrets::PluginSecretStore for VerifyFixtureCredentials {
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
impl VerifyFixtureCredentials {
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
}

// Existing control-HTTP fixture behavior, with one explicit fixed diagnostic
// response. It never discovers or calls an engineering MCP tool or vendor API.
async fn verify_fixture_control(
    manager: &PluginManager,
) -> (Arc<AtomicU64>, tokio::task::JoinHandle<()>) {
    verify_fixture_control_with_failure(manager, None, None).await
}

#[tokio::test]
async fn reconnect_joins_the_matching_automatic_check() {
    let (_directory, manager, _, _) = managed_connection_policy_fixture(Some(true));
    let (sender, receiver) = tokio::sync::watch::channel(None);
    *manager.connection_flight.lock().unwrap() = Some((7, receiver));
    let joined = tokio::spawn({
        let manager = manager.clone();
        async move {
            manager
                .verify_connection(super::super::commands::VerifyPluginConnectionRequestV1 {
                    package_id: "dlubal-rfem".into(),
                    expected_revision: 7,
                    request_id: uuid::Uuid::new_v4(),
                })
                .await
        }
    });
    tokio::task::yield_now().await;
    sender.send(Some(Err(PluginError::PluginBusy))).unwrap();
    assert!(matches!(
        joined.await.unwrap(),
        Err(PluginError::PluginBusy)
    ));
    assert!(matches!(
        manager
            .verify_connection(super::super::commands::VerifyPluginConnectionRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: 8,
                request_id: uuid::Uuid::new_v4(),
            })
            .await,
        Err(PluginError::PluginBusy)
    ));
}

#[tokio::test]
async fn reconnect_pending_rhino_waits_for_an_actual_connection() {
    let (_directory, manager, verified, bytes, root) = setup_package(true, "rhino", false);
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
    let before = manager.get("rhino").unwrap();
    assert!(before.enabled);
    let result = tokio::time::timeout(std::time::Duration::from_millis(50), manager
        .reconnect(super::super::commands::ReconnectPluginRequestV1 {
            package_id: "rhino".into(),
            expected_revision: before.revision,
            request_id: uuid::Uuid::new_v4(),
        }))
        .await;
    assert!(result.is_err(), "notification alone is not a successful reconnect result");
    assert!(manager
        .operations
        .latest_for_package("rhino")
        .unwrap()
        .is_none());
}

async fn verify_fixture_control_with_failure(
    manager: &PluginManager,
    failure: Option<&'static str>,
    requests: Option<Arc<StdMutex<Vec<serde_json::Value>>>>,
) -> (Arc<AtomicU64>, tokio::task::JoinHandle<()>) {
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
    let diagnostics = Arc::new(AtomicU64::new(0));
    let counted = diagnostics.clone();
    let host = manager.host_generation.clone();
    let task = tokio::spawn(async move {
        let mut connectors = vec![];
        let mut dropped_completion = false;
        let mut verification_settled = false;
        let mut last_idle_publication = tokio::time::Instant::now();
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
            if let Some(requests) = &requests {
                requests.lock().unwrap().push(value.clone());
            }
            if failure == Some("diagnosticBeyondObservationBudget") {
                if headers.contains("/plugin-runtime/host-snapshot ")
                    && value["executionObservations"]
                        .as_array()
                        .is_some_and(|items| {
                            items.iter().any(|item| {
                                item["state"] == "idle"
                                    && item["sequence"].as_u64().unwrap_or(0) > 0
                            })
                        })
                {
                    last_idle_publication = tokio::time::Instant::now();
                }
                if value["action"] == "verify"
                    && value.get("observed").is_some()
                    && last_idle_publication.elapsed() >= std::time::Duration::from_secs(5)
                {
                    let body = br#"{"error":{"category":"resourceUnverifiable"}}"#;
                    stream.write_all(format!("HTTP/1.1 409 Conflict\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",body.len()).as_bytes()).await.unwrap();
                    stream.write_all(body).await.unwrap();
                    continue;
                }
            }
            if matches!(
                failure,
                Some(
                    "completionAckLost"
                        | "authenticationAckLost"
                        | "completionAckLostPublicationRejected"
                )
            ) && value["action"] == "verify"
                && value.get("observed").is_some()
                && !dropped_completion
            {
                dropped_completion = true;
                continue;
            }
            if value["action"] == "verify" && value.get("observed").is_some() {
                verification_settled = true;
            }
            if failure == Some("completionAckLostPublicationRejected")
                && verification_settled
                && headers.contains("/plugin-runtime/installations/")
            {
                let body = br#"{"error":{"category":"invalidRequest"}}"#;
                stream.write_all(format!("HTTP/1.1 403 Forbidden\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",body.len()).as_bytes()).await.unwrap();
                stream.write_all(body).await.unwrap();
                continue;
            }
            let response = if headers.contains("/diagnostics/application-info ") {
                counted.fetch_add(1, Ordering::SeqCst);
                if failure == Some("diagnosticBeyondObservationBudget") {
                    tokio::time::sleep(std::time::Duration::from_secs(6)).await;
                }
                serde_json::json!({"schemaVersion":2,"operationId":value["operationId"],"generation":value["expectedGeneration"],
                    "revision":value["expectedRevision"],"secretRevision":value["expectedSecretRevision"],
                    "resourceRevision":value["expectedResourceRevision"],"kind":"applicationInfo",
                    "status":if failure == Some("resultUnknown") {"storedUnverified"} else if failure == Some("authenticationAckLost") {"authenticationFailed"} else {"connected"},
                    "failureCategory":if failure == Some("resultUnknown") {Some("resultUnknown")} else if failure == Some("authenticationAckLost") {Some("authenticationFailed")} else {None}})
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
    .unwrap();
    *manager.agent.write().await = Some(Arc::new(client));
    (diagnostics, task)
}

#[tokio::test]
async fn unknown_verification_retains_exact_maintenance_without_replaying_diagnostic() {
    for failure in [
        "diagnosticBeyondObservationBudget",
        "completionAckLostPublicationRejected",
        "authenticationAckLost",
        "resultUnknown",
        "completionAckLost",
    ] {
        let (_directory, mut manager, record, owned) =
            managed_connection_policy_fixture(Some(true));
        let credentials = Arc::new(VerifyFixtureCredentials::default());
        let owner = Arc::get_mut(&mut manager).unwrap();
        owner.packages.credentials = credentials;
        let package = dlubal_rfem::SoftwareDetector::new([0; 32]);
        *package.software_evidence.lock().unwrap() =
            Some(vec![dlubal_rfem::software::SoftwareEvidence {
                registry_identity: "isolated-verification-policy".into(),
                canonical_executable: "C:/isolated-policy/RFEM6.exe".into(),
                registry_version: "6.14.0013.249".into(),
                file_version: "6.14.0013.249".into(),
                product_version: "6.14.0013.249".into(),
                architecture: "x86_64".into(),
                executable_digest: sha256(b"isolated-verification-policy"),
                trusted_publisher: true,
            }]);
        owner.packages.dlubal_rfem = Arc::new(package);
        let mut software = record.software_identity.clone().unwrap();
        software.safe_identity = manager.packages.dlubal_rfem.detect().unwrap()[0]
            .safe_identity
            .clone();
        let mut descriptor = serde_json::to_value(owned.descriptor).unwrap();
        descriptor["softwareIdentity"] = serde_json::json!(software.safe_identity);
        let captured = Arc::new(StdMutex::new(Vec::new()));
        let (diagnostics, server) =
            verify_fixture_control_with_failure(&manager, Some(failure), Some(captured.clone()))
                .await;
        // This policy fixture injects an owned controlled process below; its
        // synthetic archive is not an executable Provider. Seed the credential
        // before software detection, then restore the exact verification evidence.
        let software_evidence = manager
            .packages
            .dlubal_rfem
            .software_evidence
            .lock()
            .unwrap()
            .replace(vec![]);
        let seeded = manager
            .set_secret_generic(super::super::commands::SetPluginSecretRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
                field_id: "dlubal-api-key".into(),
                value: "isolated-not-a-real-api-key".into(),
            })
            .await;
        *manager
            .packages
            .dlubal_rfem
            .software_evidence
            .lock()
            .unwrap() = software_evidence;
        seeded.unwrap();
        let maintenance = manager
            .acquire_resource_maintenance("dlubal-rfem", uuid::Uuid::new_v4(), "configure")
            .await
            .unwrap();
        let current = manager.installer.configuration("dlubal-rfem").unwrap();
        let mut candidate = Some(
            super::super::host::runtime::shutdown_tests::owned_native_fixture_source(
                1,
                false,
                super::super::host::runtime::ExecutionState::Idle,
                false,
                false,
            )
            .await,
        );
        struct ControlledStatus {
            sequence: AtomicU64,
            state: Arc<AtomicU64>,
        }
        impl super::super::host::runtime::ProviderStatusDecoder for ControlledStatus {
            fn decode(
                &self,
                _: &[u8],
            ) -> Result<super::super::host::runtime::ProviderExecutionViewV1, PluginError>
            {
                use super::super::host::runtime::{ExecutionState, ProviderExecutionViewV1};
                Ok(ProviderExecutionViewV1 {
                    generation: 1,
                    sequence: self.sequence.fetch_add(1, Ordering::SeqCst) + 1,
                    state: match self.state.load(Ordering::SeqCst) {
                        1 => ExecutionState::Running,
                        2 => ExecutionState::Idle,
                        _ => ExecutionState::Unknown,
                    },
                })
            }
        }
        let state = Arc::new(AtomicU64::new(2));
        manager
            .finalize_prepared_resource(
                &maintenance,
                (manager.installer.records().unwrap().revision, &current),
                (
                    super::super::host::agent_contract_validation::decode_private_control(
                        &serde_json::to_vec(&descriptor).unwrap(),
                    )
                    .unwrap(),
                    &software,
                ),
                &mut candidate,
                Some(Arc::new(ControlledStatus {
                    sequence: AtomicU64::new(1),
                    state: state.clone(),
                })),
            )
            .await
            .unwrap();
        let request_id = uuid::Uuid::new_v4();
        // A retired data-only observer can share a resource reference across
        // process generations. It must never own the new live verification.
        let installed = manager.installer.package_records().unwrap().remove(0);
        let old_probe = Arc::new(Mutex::new(ColdResourceObservation {
            native_lease_generation: None,
            publication: manager.snapshot_publish.clone(),
            resource: manager.installed_resource(&installed).unwrap(),
            generation: 17,
            candidate: None,
            terminal: Some(super::super::host::runtime::ProviderExecutionViewV1 {
                generation: 17,
                sequence: 1,
                state: super::super::host::runtime::ExecutionState::Idle,
            }),
            maintenance_operation: None,
            pending_completion: None,
        }));
        manager
            .cold_observations
            .lock()
            .unwrap()
            .insert(record.connector_instance_id.clone(), old_probe.clone());
        let result = manager
            .verify_connection(super::super::commands::VerifyPluginConnectionRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id,
            })
            .await;
        let retained = manager
            .package_maintenance
            .lock()
            .unwrap()
            .get(&request_id.to_string())
            .cloned();
        if failure == "diagnosticBeyondObservationBudget" {
            let count = diagnostics.load(Ordering::SeqCst);
            manager.shutdown().await;
            server.abort();
            let view = result.expect("a returned diagnostic must refresh actual idle evidence before completing its original maintenance");
            assert!(view.engineering_ready);
            assert!(retained.is_none());
            assert_eq!(
                count, 1,
                "no diagnostic replay to refresh lifecycle evidence"
            );
            continue;
        }
        let second = manager
            .verify_connection(super::super::commands::VerifyPluginConnectionRequestV1 {
                package_id: "dlubal-rfem".into(),
                expected_revision: manager.installer.records().unwrap().revision,
                request_id: uuid::Uuid::new_v4(),
            })
            .await;
        let dispatches = diagnostics.load(Ordering::SeqCst);
        let live = manager
            .owned_managed
            .lock()
            .unwrap()
            .get(&record.connector_instance_id)
            .cloned()
            .unwrap();
        let running = live
            .process
            .lock()
            .await
            .as_mut()
            .unwrap()
            .is_running()
            .unwrap();
        let completed = captured
            .lock()
            .unwrap()
            .iter()
            .any(|r| r["operationId"] == request_id.to_string() && r.get("observed").is_some());
        let old_probe_untouched = old_probe.lock().await.maintenance_operation.is_none();
        // Reconciliation may only republish actual lifecycle evidence and ask the
        // original Agent for its receipt. It must not invoke the diagnostic again.
        let mut held = Vec::new();
        for (control, expected) in [
            (1, super::super::host::runtime::ExecutionState::Running),
            (0, super::super::host::runtime::ExecutionState::Unknown),
            (2, super::super::host::runtime::ExecutionState::Idle),
        ] {
            state.store(control, Ordering::SeqCst);
            tokio::time::timeout(std::time::Duration::from_secs(3), async {
                loop {
                    if manager
                        .observe_provider_status("dlubal-rfem")
                        .unwrap()
                        .state
                        == expected
                    {
                        break;
                    }
                    tokio::time::sleep(std::time::Duration::from_millis(20)).await;
                }
            })
            .await
            .unwrap();
            if control == 2 {
                let active = manager.mutation.lock().await;
                manager.publish_snapshot().await.unwrap();
                assert!(
                    manager
                        .package_maintenance
                        .lock()
                        .unwrap()
                        .contains_key(&request_id.to_string()),
                    "publication cannot settle while the command mutation guard remains active"
                );
                drop(active);
            }
            let publication = manager.publish_snapshot().await;
            if failure == "completionAckLostPublicationRejected" && control == 2 {
                assert!(publication.is_err(),"the fixture must refuse the connected publication after its old-revision renewal ACK");
            } else {
                publication.unwrap();
            }
            held.push(
                manager
                    .package_maintenance
                    .lock()
                    .unwrap()
                    .contains_key(&request_id.to_string()),
            );
        }
        let requests = captured.lock().unwrap().clone();
        let final_dispatches = diagnostics.load(Ordering::SeqCst);
        let final_view = manager.get("dlubal-rfem").unwrap();
        manager.shutdown().await;
        server.abort();
        assert!(
            matches!(
                result,
                Err(PluginError::ResultUnknown | PluginError::AgentUnavailable)
            ),
            "{result:?}"
        );
        assert!(
            matches!(second, Err(PluginError::ResultUnknown)),
            "{second:?}"
        );
        assert_eq!(dispatches, 1);
        assert!(running);
        assert!(
            old_probe_untouched,
            "a live verification cannot borrow a different generation's cold observer"
        );
        assert_eq!(completed, failure != "resultUnknown");
        let retained =
            retained.expect("unknown verification must retain the original acknowledged grant");
        let original = serde_json::to_value(retained.request).unwrap();
        assert_eq!(original["operationId"], request_id.to_string());
        assert_eq!(original["action"], "verify");
        assert_eq!(
            held,
            vec![true, true, false],
            "{failure}: only observed idle may settle the original owner"
        );
        assert_eq!(final_dispatches, 1);
        assert_eq!(final_view.engineering_ready, failure == "completionAckLost",
        "an acknowledged original completion must retain its validated connection result without another diagnostic");
        assert_eq!(final_view.connection_settings.state, if failure == "authenticationAckLost" {
        super::super::host::types::PluginConnectionStateV1::AuthenticationFailed
    } else if failure == "completionAckLost" {
        super::super::host::types::PluginConnectionStateV1::Connected
    } else {super::super::host::types::PluginConnectionStateV1::StoredUnverified},
        "the typed diagnostic cause must survive completion ACK loss without retrying authentication");
        let completions: Vec<_> = requests
            .iter()
            .filter(|r| r["operationId"] == request_id.to_string() && r.get("observed").is_some())
            .collect();
        assert!(!completions.is_empty());
        for completion in completions {
            assert_eq!(
                completion["observed"],
                if failure != "resultUnknown" {
                    "completed"
                } else {
                    "compensated"
                }
            );
        }
        assert_eq!(
            requests
                .iter()
                .filter(|r| r["action"] == "verify" && r.get("observed").is_none())
                .count(),
            1
        );
    }
}

#[tokio::test]
async fn saved_key_immediate_verify_without_software_is_typed_and_does_not_dispatch() {
    let (_directory, mut manager, verified, bytes, root) =
        setup_package(false, "dlubal-rfem", true);
    let credentials = Arc::new(VerifyFixtureCredentials::default());
    let owner = Arc::get_mut(&mut manager).unwrap();
    owner.packages.credentials = credentials.clone();
    let package = dlubal_rfem::SoftwareDetector::new([0; 32]);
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
        owner.packages.credentials = credentials.clone();
        let package = dlubal_rfem::SoftwareDetector::new([0; 32]);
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
    use super::super::host::types::PluginConnectionStateV1;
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
    let plugin_version = candidate["release"]["pluginVersion"].as_str().unwrap();
    candidate["archive"]["url"] = serde_json::json!(format!("https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-dlubal-rfem-v{plugin_version}/dlubal-rfem-{plugin_version}-windows-x86_64-dlubal-rfem-6.zip"));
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
    manager.final_install_clock.store(10, Ordering::Release);

    let credentials = Arc::new(VerifyFixtureCredentials::default());
    let owner = Arc::get_mut(&mut manager).unwrap();
    owner.packages.credentials = credentials.clone();
    let package = dlubal_rfem::SoftwareDetector::new([0; 32]);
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
    // No configure_agent/background loop is started. Saving must finish its
    // transport transition before returning the revision used by explicit Verify.
    assert!(!manager.reconciliation_started.load(Ordering::Acquire));
    let exercise = tokio::spawn({
        let manager = manager.clone();
        let diagnostics = diagnostics.clone();
        async move {
            let saved = manager
                .set_secret_generic(super::super::commands::SetPluginSecretRequestV1 {
                    package_id: "dlubal-rfem".into(),
                    expected_revision: manager.installer.records().unwrap().revision,
                    request_id: uuid::Uuid::new_v4(),
                    field_id: "dlubal-api-key".into(),
                    value: "isolated-not-a-real-api-key".into(),
                })
                .await
                .expect("save isolated fixture Key and finish transport preparation");
            assert!(saved.mcp_ready && !saved.engineering_ready);
            assert_eq!(
                saved.connection_settings.state,
                PluginConnectionStateV1::StoredUnverified
            );
            assert_eq!(
                diagnostics.load(Ordering::SeqCst),
                0,
                "saving must not authenticate"
            );
            manager
                .reconcile_installed_managed_providers()
                .await
                .unwrap();
            assert_eq!(saved.revision, manager.get("dlubal-rfem").unwrap().revision);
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
                let ordinary = manager.get_configuration("dlubal-rfem").unwrap();
                let replaced = manager
                    .set_secret_generic(super::super::commands::SetPluginSecretRequestV1 {
                        package_id: "dlubal-rfem".into(),
                        expected_revision: first.revision,
                        request_id: uuid::Uuid::new_v4(),
                        field_id: "dlubal-api-key".into(),
                        value: "isolated-replacement-not-a-real-api-key".into(),
                    })
                    .await
                    .expect("saved replacement must return its completed transport revision");
                assert!(replaced.mcp_ready && !replaced.engineering_ready);
                assert_eq!(
                    diagnostics.load(Ordering::SeqCst),
                    1,
                    "replacement must not authenticate"
                );
                manager
                    .reconcile_installed_managed_providers()
                    .await
                    .unwrap();
                assert_eq!(
                    replaced.revision,
                    manager.get("dlubal-rfem").unwrap().revision
                );
                assert_eq!(
                    replaced.revision,
                    manager.get("dlubal-rfem").unwrap().revision
                );
                let configuration = manager.get_configuration("dlubal-rfem").unwrap();
                assert_eq!(configuration.revision, ordinary.revision);
                assert_eq!(
                    configuration.effective_resource_revision,
                    ordinary.effective_resource_revision
                );
                assert_eq!(configuration.values, ordinary.values);
                assert_eq!(configuration.secret_slots[0].revision, 2);
                assert_eq!(
                    configuration.secret_slots[0].status,
                    PluginConnectionStateV1::StoredUnverified
                );
                assert_eq!(
                    manager.installer.package_records().unwrap()[0].generation,
                    2
                );
                manager
                    .verify_connection(super::super::commands::VerifyPluginConnectionRequestV1 {
                        package_id: "dlubal-rfem".into(),
                        expected_revision: replaced.revision,
                        request_id: uuid::Uuid::new_v4(),
                    })
                    .await
                    .expect("only explicit verification authenticates the new credential resource");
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
                assert_eq!(replacement_descriptor["generation"], 3);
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
                drop(process);
                let saved_without_software = manager
                    .set_secret_generic(super::super::commands::SetPluginSecretRequestV1 {
                        package_id: "dlubal-rfem".into(),
                        expected_revision: public.revision,
                        request_id: uuid::Uuid::new_v4(),
                        field_id: "dlubal-api-key".into(),
                        value: "isolated-unavailable-software-key".into(),
                    })
                    .await
                    .expect("software unavailability must not roll back a saved Key");
                assert!(!saved_without_software.engineering_ready);
                assert_eq!(
                    saved_without_software.connection_settings.secret_slots[0].revision,
                    3
                );
                assert_eq!(
                    manager.installer.package_records().unwrap()[0].generation,
                    3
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
    assert_eq!(generation, 3);
    assert_eq!(
        count, 3,
        "only three explicit compatible verification requests issue diagnostics; saving and software loss issue none"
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
                verification_owner: None,
                verification_completion: Arc::new(StdMutex::new(None)),
                agent,
                request,
                decision,
                cold_observation: None,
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

#[tokio::test]
async fn staged_install_rechecks_new_authenticated_revocation_before_publication() {
    let (directory, manager, verified, bytes, root) = setup(false);
    let request = super::super::commands::InstallPluginRequestV3 {
        package_id: "fixture-engineering".into(),
        expected_revision: 1,
        request_id: uuid::Uuid::new_v4(),
    };
    let operation = manager.create_generic_install(&request, &verified).unwrap();
    let gate = manager.mutation.lock().await;
    let worker_manager = manager.clone();
    let worker_operation = operation.operation_id.clone();
    let worker_verified = verified.clone();
    let worker_bytes = bytes.clone();
    let worker = tokio::spawn(async move {
        worker_manager
            .commit_generic_package(
                &worker_operation,
                &request,
                &worker_verified,
                &root,
                10,
                worker_bytes,
            )
            .await
    });
    tokio::time::timeout(std::time::Duration::from_secs(10), async {
        loop {
            if manager
                .get_operation(uuid::Uuid::parse_str(&operation.operation_id).unwrap())
                .unwrap()
                .stage
                == PluginOperationStageV2::Verifying
            {
                break;
            }
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
    })
    .await
    .unwrap();
    assert!(directory
        .path()
        .join("staging")
        .join(&operation.operation_id)
        .is_dir());
    assert!(directory
        .path()
        .join("staging")
        .join(format!("{}.zip", operation.operation_id))
        .is_file());
    let old_cache = manager.market.cached().unwrap().digest;
    let mut revoked = verified.signed.clone();
    revoked.revoked = true;
    revoked.signature = SigningKey::from_bytes(&[9; 32])
        .sign(&revoked.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|value| format!("{value:02x}"))
        .collect();
    let mut files = market_files(revoked, &bytes, 2, vec![]);
    files.remove(MARKET_PATH); // Authenticated header survives a failed tree.
    assert!(manager
        .market
        .refresh_tree(&OfficialSourceV1::approved(), &"2".repeat(40), files, 11)
        .is_err());
    assert_eq!(manager.market.cached().unwrap().digest, old_cache);
    assert!(matches!(
        manager
            .market
            .trust()
            .unwrap()
            .verify(&verified.signed, 11, None),
        Err(PluginError::ReleaseRevoked)
    ));
    drop(gate);
    let result = worker.await.unwrap();
    assert!(
        result.is_err(),
        "final publication must use current authority: {result:?}"
    );
    assert!(
        manager.installer.package_records().unwrap().is_empty(),
        "revoked staged bytes must never become installed"
    );
    assert_eq!(manager.installer.records().unwrap().revision, 1);
    let staging = directory.path().join("staging");
    assert!(!staging.join(&operation.operation_id).exists());
    assert!(!staging
        .join(format!("{}.zip", operation.operation_id))
        .exists());
    let journal: serde_json::Value = super::super::host::snapshot::read_json_snapshot(
        &directory
            .path()
            .join("journals")
            .join(format!("{}.jsonl", operation.operation_id)),
        None,
        1024 * 1024,
        48 * 1024 * 1024,
    )
    .unwrap()
    .unwrap();
    assert_eq!(
        journal["phase"], "aborted",
        "discard must retain the compensated journal"
    );
}

#[tokio::test]
async fn staged_install_rechecks_expiration_using_fresh_commit_clock() {
    let (directory, manager, verified, bytes, root) = setup(false);
    manager.final_install_clock.store(10, Ordering::Release);
    let request = super::super::commands::InstallPluginRequestV3 {
        package_id: "fixture-engineering".into(),
        expected_revision: 1,
        request_id: uuid::Uuid::new_v4(),
    };
    let operation = manager.create_generic_install(&request, &verified).unwrap();
    let gate = manager.mutation.lock().await;
    let worker_manager = manager.clone();
    let operation_id = operation.operation_id.clone();
    let worker = tokio::spawn(async move {
        worker_manager
            .commit_generic_package(&operation_id, &request, &verified, &root, 10, bytes)
            .await
    });
    tokio::time::timeout(std::time::Duration::from_secs(10), async {
        loop {
            if manager
                .get_operation(uuid::Uuid::parse_str(&operation.operation_id).unwrap())
                .unwrap()
                .stage
                == PluginOperationStageV2::Verifying
            {
                break;
            }
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
    })
    .await
    .unwrap();
    manager.final_install_clock.store(9999, Ordering::Release);
    drop(gate);
    let result = worker.await.unwrap();
    assert!(
        matches!(result, Err(PluginError::ReleaseExpired)),
        "commit cannot reuse its original accepted_at: {result:?}"
    );
    assert!(manager.installer.package_records().unwrap().is_empty());
    assert_eq!(manager.installer.records().unwrap().revision, 1);
    assert!(!directory
        .path()
        .join("staging")
        .join(&operation.operation_id)
        .exists());
    assert!(!directory
        .path()
        .join("staging")
        .join(format!("{}.zip", operation.operation_id))
        .exists());
}

#[tokio::test]
async fn rejected_update_authority_compensates_exact_agent_grant_without_publishing_prepared_asset()
{
    let fixture = ReplacementFixture::new_with_live_control(true).await;
    fixture.maintenance.finish("compensated").await.unwrap();
    let (next, bytes, root, _, receipt) = super::generic_transaction_fixtures::signed_package(
        false,
        false,
        "fixture-engineering",
        false,
        "0.2.0",
    );
    fixture
        .manager
        .market
        .refresh_tree(
            &OfficialSourceV1::approved(),
            &"2".repeat(40),
            market_files(receipt, &bytes, 2, vec![]),
            11,
        )
        .unwrap();
    let before = fixture
        .manager
        .installer
        .package_records()
        .unwrap()
        .remove(0);
    let revision = fixture.manager.installer.records().unwrap().revision;
    let request = super::super::commands::InstallPluginRequestV3 {
        package_id: "fixture-engineering".into(),
        expected_revision: revision,
        request_id: uuid::Uuid::new_v4(),
    };
    let operation = fixture
        .manager
        .create_generic_install(&request, &next)
        .unwrap();
    let gate = fixture.manager.mutation.lock().await;
    let manager = fixture.manager.clone();
    let operation_id = operation.operation_id.clone();
    let worker = tokio::spawn(async move {
        manager
            .commit_generic_package(&operation_id, &request, &next, &root, 11, bytes)
            .await
    });
    tokio::time::timeout(std::time::Duration::from_secs(10), async {
        loop {
            if fixture
                .manager
                .get_operation(uuid::Uuid::parse_str(&operation.operation_id).unwrap())
                .unwrap()
                .stage
                == PluginOperationStageV2::Verifying
            {
                break;
            }
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
    })
    .await
    .unwrap();
    fixture
        .manager
        .final_install_clock
        .store(9999, Ordering::Release);
    drop(gate);
    let outcome = worker.await.unwrap();
    let after = fixture
        .manager
        .installer
        .package_records()
        .unwrap()
        .remove(0);
    let after_revision = fixture.manager.installer.records().unwrap().revision;
    let retained_grant = fixture
        .manager
        .package_maintenance
        .lock()
        .unwrap()
        .contains_key(&operation.operation_id);
    let stopped = fixture.old.process.lock().await.is_none();
    let terminal = fixture.old.terminal.lock().unwrap().is_some();
    let retry = fixture
        .manager
        .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "update")
        .await;
    let retry_accepted = retry.is_ok();
    if let Ok(retry) = retry {
        retry.finish("compensated").await.unwrap();
    }
    let staging = fixture._directory.path().join("staging");
    let staged_directory_exists = staging.join(&operation.operation_id).exists();
    let staged_archive_exists = staging
        .join(format!("{}.zip", operation.operation_id))
        .exists();
    let journal: serde_json::Value = super::super::host::snapshot::read_json_snapshot(
        &fixture
            ._directory
            .path()
            .join("journals")
            .join(format!("{}.jsonl", operation.operation_id)),
        None,
        1024 * 1024,
        48 * 1024 * 1024,
    )
    .unwrap()
    .unwrap();
    fixture.cleanup().await;
    assert!(!staged_directory_exists && !staged_archive_exists);
    assert_eq!(journal["phase"], "aborted");
    assert!(
        matches!(outcome, Err(PluginError::ReleaseExpired)),
        "{outcome:?}"
    );
    assert_eq!(
        serde_json::to_value(&after).unwrap(),
        serde_json::to_value(&before).unwrap()
    );
    assert_eq!(after_revision, revision);
    assert!(
        stopped && terminal,
        "the exact old resource remains proved terminal, not restarted"
    );
    assert!(
        !retained_grant,
        "a proven unentered publication must settle its existing update grant"
    );
    assert!(
        retry_accepted,
        "the real Agent must accept a new operation after compensated completion"
    );
}

// Concurrent loopback control fixture: fixed typed Host routes, no MCP/SDK/tools.
// Its request trace excludes descriptors, credentials and authorization headers.
async fn hard_trust_control_fixture(
    manager: &Arc<PluginManager>,
    block_drain: bool,
    drain_reply: serde_json::Value,
) -> (
    tokio::task::JoinHandle<()>,
    Arc<StdMutex<Vec<(String, serde_json::Value)>>>,
    Arc<tokio::sync::Notify>,
    Arc<tokio::sync::Notify>,
) {
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
    let trace = Arc::new(StdMutex::new(Vec::new()));
    let connectors = Arc::new(StdMutex::new(BTreeMap::<String, u64>::new()));
    let drained = Arc::new(StdMutex::new(BTreeSet::<(String, u64)>::new()));
    let seen = Arc::new(tokio::sync::Notify::new());
    let release = Arc::new(tokio::sync::Notify::new());
    let host = manager.host_generation.clone();
    let captures = trace.clone();
    let noticed = seen.clone();
    let released = release.clone();
    let server = tokio::spawn(async move {
        let mut handlers = tokio::task::JoinSet::new();
        loop {
            let (mut stream, _) = listener.accept().await.unwrap();
            let (trace, connectors, drained, seen, release, host, drain_reply) = (
                captures.clone(),
                connectors.clone(),
                drained.clone(),
                noticed.clone(),
                released.clone(),
                host.clone(),
                drain_reply.clone(),
            );
            handlers.spawn(async move {
                let mut bytes = Vec::new();
                let end = loop {
                    let mut block = [0u8; 4096];
                    let count = stream.read(&mut block).await.unwrap();
                    if count == 0 { return; }
                    bytes.extend_from_slice(&block[..count]);
                    if let Some(end) = bytes.windows(4).position(|part| part == b"\r\n\r\n") { break end + 4; }
                    assert!(bytes.len() < 65536);
                };
                let headers = String::from_utf8_lossy(&bytes[..end]).to_ascii_lowercase();
                let path = headers.lines().next().unwrap().split_whitespace().nth(1).unwrap().to_owned();
                let length: usize = headers.lines().find_map(|line| line.strip_prefix("content-length:")).unwrap().trim().parse().unwrap();
                assert!(length < 4 * 1024 * 1024);
                while bytes.len() < end + length {
                    let mut block = [0u8; 4096];
                    let count = stream.read(&mut block).await.unwrap();
                    if count == 0 { return; }
                    bytes.extend_from_slice(&block[..count]);
                }
                let body: serde_json::Value = serde_json::from_slice(&bytes[end..end+length]).unwrap();
                let is_drain = path.ends_with("/drain");
                trace.lock().unwrap().push((path.clone(), if is_drain || path.ends_with("/renew") { body.clone() } else { serde_json::Value::Null }));
                let response = if is_drain {
                    seen.notify_one();
                    if block_drain { release.notified().await; }
                    let id = path.split('/').nth(3).unwrap().to_owned();
                    drained.lock().unwrap().insert((id, body["expectedGeneration"].as_u64().unwrap()));
                    drain_reply
                } else {
                    if let Some(items) = body["connectors"].as_array() {
                        *connectors.lock().unwrap() = items.iter().map(|entry| (entry["connectorInstanceId"].as_str().unwrap().to_owned(),entry["generation"].as_u64().unwrap())).collect();
                    }
                    let statuses: Vec<_> = connectors.lock().unwrap().iter().map(|(id, generation)| serde_json::json!({"connectorInstanceId":id,"generation":generation,"status":if drained.lock().unwrap().contains(&(id.clone(),*generation)) {"draining"} else {"attached"},"inFlight":0})).collect();
                    serde_json::json!({"schemaVersion":1,"hostGeneration":host,"revision":body["revision"].as_u64().unwrap_or(1),"leaseActive":true,"connectors":statuses})
                };
                let bytes = serde_json::to_vec(&response).unwrap();
                stream.write_all(format!("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",bytes.len()).as_bytes()).await.unwrap();
                stream.write_all(&bytes).await.unwrap();
            });
        }
    });
    manager
        .reconciliation_started
        .store(true, Ordering::Release);
    manager
        .rhino_listener_started
        .store(true, Ordering::Release);
    manager
        .configure_agent(
            AgentPluginClient::new(
                &endpoint,
                "hard-trust-fixture-control-0123456789abcdef".into(),
            )
            .unwrap(),
            Arc::new(|_| {}),
        )
        .await;
    (server, trace, seen, release)
}

fn retain_owned_revocation_fixture(manager: &PluginManager) {
    let record = manager.installer.package_records().unwrap().remove(0);
    let (_, bytes, _, _, _) = super::generic_transaction_fixtures::signed_package(
        false,
        false,
        "fixture-engineering",
        false,
        "0.1.0",
    );
    assert_eq!(sha256(&bytes), record.original_receipt.archive.sha256);
    let mut revoked = record.original_receipt;
    revoked.revoked = true;
    revoked.signature = SigningKey::from_bytes(&[9; 32])
        .sign(&revoked.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|value| format!("{value:02x}"))
        .collect();
    let mut files = market_files(revoked, &bytes, 2, vec![]);
    files.remove(MARKET_PATH);
    assert!(manager
        .market
        .refresh_tree(&OfficialSourceV1::approved(), &"2".repeat(40), files, 11)
        .is_err());
}

#[tokio::test]
async fn hard_revocation_drains_exact_owned_epoch_before_renewing_global_host_liveness() {
    let mut fixture = ReplacementFixture::new().await;
    fixture.finish().await.unwrap();
    let owned = fixture
        .manager
        .owned_managed
        .lock()
        .unwrap()
        .values()
        .next()
        .unwrap()
        .clone();
    let (server, trace, seen, release) = hard_trust_control_fixture(
        &fixture.manager,
        true,
        serde_json::json!({"schemaVersion":1,"status":"draining","inFlight":0}),
    )
    .await;
    let revision = fixture.manager.published_revision.load(Ordering::Acquire);
    trace.lock().unwrap().clear();
    retain_owned_revocation_fixture(&fixture.manager);
    let process_writer = owned.process.lock().await;
    let manager = fixture.manager.clone();
    let mut renewal = tokio::spawn(async move {
        let _guard = manager.snapshot_publish.lock().await;
        let agent = manager.agent.read().await.clone().unwrap();
        manager.renew_published_snapshot(&agent, revision).await
    });
    let mut early = None;
    let saw_drain = tokio::select! {
        _ = seen.notified() => true,
        result = &mut renewal => { early = Some(result.unwrap()); false },
        _ = tokio::time::sleep(std::time::Duration::from_secs(5)) => false,
    };
    let before_ack = trace.lock().unwrap().clone();
    let ack_withdrawn = owned.attached_revision.load(Ordering::Acquire) == 0;
    drop(process_writer);
    release.notify_one();
    let outcome = if let Some(result) = early {
        result
    } else {
        renewal.await.unwrap()
    };
    let after_ack = trace.lock().unwrap().clone();
    let live = owned
        .process
        .lock()
        .await
        .as_mut()
        .unwrap()
        .is_running()
        .unwrap();
    let retained = Arc::ptr_eq(
        &owned,
        fixture
            .manager
            .owned_managed
            .lock()
            .unwrap()
            .values()
            .next()
            .unwrap(),
    );
    fixture.cleanup().await;
    server.abort();
    assert!(
        saw_drain,
        "current authenticated revocation must reach existing Agent drain before renewal"
    );
    assert!(
        before_ack.iter().all(|(path, _)| !path.ends_with("/renew")),
        "no renewal may precede a verified drain ACK"
    );
    assert!(ack_withdrawn);
    assert!(
        outcome.is_ok(),
        "drain ACK allows global liveness for other capabilities: {outcome:?}"
    );
    assert_eq!(
        after_ack[0].0,
        format!(
            "/plugin-runtime/connectors/{}/drain",
            *owned.descriptor.connector_instance_id
        )
    );
    assert_eq!(
        after_ack[0].1,
        serde_json::json!({"expectedGeneration":owned.descriptor.generation.get(),"expectedRevision":revision})
    );
    assert!(after_ack.iter().any(|(path, _)| path.ends_with("/renew")));
    assert_eq!(owned.attached_revision.load(Ordering::Acquire), 0);
    assert!(
        live && retained,
        "hard restriction withdraws capability without destroying process/resource ownership"
    );
}

#[tokio::test]
async fn hard_revocation_unverified_drain_ack_never_renews_or_destroys_owned_process() {
    for reply in [
        serde_json::json!({"schemaVersion":1,"status":"attached","inFlight":0}),
        serde_json::json!({"schemaVersion":2,"status":"draining","inFlight":0}),
    ] {
        let mut fixture = ReplacementFixture::new().await;
        fixture.finish().await.unwrap();
        let manager = fixture.manager.clone();
        let owned = manager
            .owned_managed
            .lock()
            .unwrap()
            .values()
            .next()
            .unwrap()
            .clone();
        let (server, trace, _, _) = hard_trust_control_fixture(&manager, false, reply).await;
        let revision = manager.published_revision.load(Ordering::Acquire);
        trace.lock().unwrap().clear();
        retain_owned_revocation_fixture(&manager);
        let outcome = {
            let _publication = manager.snapshot_publish.lock().await;
            let agent = manager.agent.read().await.clone().unwrap();
            manager.renew_published_snapshot(&agent, revision).await
        };
        let calls = trace.lock().unwrap().clone();
        let live = owned
            .process
            .lock()
            .await
            .as_mut()
            .is_some_and(|process| process.is_running().unwrap());
        let retained = manager
            .owned_managed
            .lock()
            .unwrap()
            .values()
            .any(|current| Arc::ptr_eq(current, &owned));
        let ack = owned.attached_revision.load(Ordering::Acquire);
        fixture.cleanup().await;
        server.abort();
        assert!(matches!(outcome, Err(PluginError::AttachmentRejected)));
        assert_eq!(
            calls
                .iter()
                .filter(|(path, _)| path.ends_with("/drain"))
                .count(),
            1
        );
        assert!(calls.iter().all(|(path, _)| !path.ends_with("/renew")));
        assert_eq!(ack, 0);
        assert!(live && retained);
    }
}

#[tokio::test]
async fn shared_package_scan_allows_fresh_revocation_and_rechecks_before_success() {
    let mut fixture = ReplacementFixture::new().await;
    fixture.finish().await.unwrap();
    let record = fixture
        .manager
        .installer
        .package_records()
        .unwrap()
        .remove(0);
    let scanner = fixture.manager.clone();
    let (entered, scanning) = std::sync::mpsc::channel();
    let (release, released) = std::sync::mpsc::channel();
    let scan = std::thread::spawn(move || {
        PluginManager::verify_shared_package_scan(
            &scanner.installer,
            &scanner.market,
            &record,
            || {
                entered.send(()).unwrap();
                released.recv().unwrap();
                scanner.installer.verify_package_directory(
                    &scanner.installer.package_path(&record.release)?,
                    &record,
                )
            },
        )
    });
    scanning
        .recv_timeout(std::time::Duration::from_secs(5))
        .unwrap();
    let authority = fixture.manager.clone();
    let (changed, change) = std::sync::mpsc::channel();
    let header = std::thread::spawn(move || {
        retain_owned_revocation_fixture(&authority);
        changed.send(()).unwrap();
    });
    let progressed_during_scan = change
        .recv_timeout(std::time::Duration::from_secs(1))
        .is_ok();
    release.send(()).unwrap();
    let outcome = scan.join().unwrap();
    header.join().unwrap();
    fixture.cleanup().await;
    assert!(
        progressed_during_scan,
        "authenticated header must not wait for an installed-directory scan"
    );
    assert!(
        matches!(outcome, Err(PluginError::ReleaseRevoked)),
        "fresh post-scan authority must reject revoked bytes: {outcome:?}"
    );
}

#[test]
fn native_activation_revoked_after_effect_persists_repair_without_replaying() {
    let (_directory, manager, verified, bytes, root) = setup(true);
    let connector = format!("ci_{}", "6".repeat(32));
    let installed = manager
        .installer
        .install_package(
            &verified,
            &bytes,
            &super::super::host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let software = SoftwareIdentityV1 {
        safe_identity: format!("si_{}", "a".repeat(32)),
        display_name: "Synthetic fixture".into(),
        product: installed.release.software.product.clone(),
        exact_build: installed.release.software.supported_builds[0].clone(),
        architecture: "x86_64".into(),
        compatibility: Compatibility::Compatible,
    };
    let calls = std::sync::atomic::AtomicUsize::new(0);
    let result = manager
        .installer
        .activate_package(
            &connector,
            software,
            &*manager.market,
            &AtomicBool::new(false),
            |_, _| {
                calls.fetch_add(1, Ordering::AcqRel);
                let mut revoked = verified.signed.clone();
                revoked.revoked = true;
                revoked.signature = SigningKey::from_bytes(&[9; 32])
                    .sign(&revoked.signing_bytes().unwrap())
                    .to_bytes()
                    .iter()
                    .map(|byte| format!("{byte:02x}"))
                    .collect();
                let mut files = market_files(revoked, &bytes, 2, vec![]);
                files.remove(MARKET_PATH);
                assert!(manager
                    .market
                    .refresh_tree(&OfficialSourceV1::approved(), &"2".repeat(40), files, 11)
                    .is_err());
                Ok(())
            },
        )
        .unwrap();
    let persisted = manager.installer.package_records().unwrap().remove(0);
    assert_eq!(calls.load(Ordering::Acquire), 1);
    assert_eq!(
        result.native_activation,
        super::super::host::installer::NativeActivationStateV2::Repair
    );
    assert_eq!(result.native_error, Some(PluginError::ReleaseRevoked));
    assert_eq!(persisted.native_activation, result.native_activation);
    assert_eq!(persisted.native_error, result.native_error);
}

#[tokio::test]
async fn staged_copy_and_progress_allow_header_before_final_record_save() {
    let (directory, manager, verified, bytes, root) = setup(false);
    let before = manager.installer.records().unwrap().revision;
    let (entered, pending) = std::sync::mpsc::channel();
    let (release, released) = std::sync::mpsc::channel();
    let released = StdMutex::new(released);
    let once = AtomicBool::new(false);
    manager.configure_operation_events(Arc::new(move |operation| {
        if operation.stage == PluginOperationStageV2::Publishing
            && !once.swap(true, Ordering::AcqRel)
        {
            entered.send(()).unwrap();
            released.lock().unwrap().recv().unwrap();
        }
    }));
    let request = super::super::commands::InstallPluginRequestV3 {
        package_id: "fixture-engineering".into(),
        expected_revision: before,
        request_id: uuid::Uuid::new_v4(),
    };
    let operation = manager.create_generic_install(&request, &verified).unwrap();
    let worker_manager = manager.clone();
    let worker_verified = verified.clone();
    let worker_bytes = bytes.clone();
    let operation_id = operation.operation_id.clone();
    let worker = tokio::spawn(async move {
        worker_manager
            .commit_generic_package(
                &operation_id,
                &request,
                &worker_verified,
                &root,
                10,
                worker_bytes,
            )
            .await
    });
    // The progress callback is in the real blocking install transaction, before
    // record publication. It must never execute while holding market authority.
    tokio::task::spawn_blocking(move || {
        pending
            .recv_timeout(std::time::Duration::from_secs(5))
            .unwrap()
    })
    .await
    .unwrap();
    let destination = manager.installer.package_path(verified.manifest()).unwrap();
    let authority = manager.clone();
    let (changed, change) = std::sync::mpsc::channel();
    let header = std::thread::spawn(move || {
        let mut revoked = verified.signed.clone();
        revoked.revoked = true;
        revoked.signature = SigningKey::from_bytes(&[9; 32])
            .sign(&revoked.signing_bytes().unwrap())
            .to_bytes()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect();
        let mut files = market_files(revoked, &bytes, 2, vec![]);
        files.remove(MARKET_PATH);
        assert!(authority
            .market
            .refresh_tree(&OfficialSourceV1::approved(), &"2".repeat(40), files, 11)
            .is_err());
        changed.send(()).unwrap();
    });
    let progressed = change
        .recv_timeout(std::time::Duration::from_secs(1))
        .is_ok();
    release.send(()).unwrap();
    let outcome = worker.await.unwrap();
    header.join().unwrap();
    assert!(
        progressed,
        "publication progress/copy must not hold live marketplace authority"
    );
    assert!(outcome.is_err());
    assert_eq!(manager.installer.records().unwrap().revision, before);
    assert!(manager.installer.package_records().unwrap().is_empty());
    let staging = directory.path().join("staging");
    assert!(!staging.join(&operation.operation_id).exists());
    assert!(!staging
        .join(format!("{}.zip", operation.operation_id))
        .exists());
    assert!(!destination.exists());
    let journal: serde_json::Value = super::super::host::snapshot::read_json_snapshot(
        &directory
            .path()
            .join("journals")
            .join(format!("{}.jsonl", operation.operation_id)),
        None,
        1024 * 1024,
        48 * 1024 * 1024,
    )
    .unwrap()
    .unwrap();
    assert_eq!(journal["phase"], "aborted");
}

#[test]
fn rejected_record_publication_preserves_preexisting_verified_destination() {
    let (_directory, manager, verified, bytes, root) = setup(false);
    let connector = format!("ci_{}", "6".repeat(32));
    let cancelled = AtomicBool::new(false);
    let initial = super::super::host::installer::PackageInstallOperationContext {
        cancelled: &cancelled,
        operation_id: uuid::Uuid::new_v4(),
        connector_id: &connector,
        expected_revision: 1,
        accepted_at: 10,
        trusted_plugin_root: &root,
        report_stage: |_| {},
    };
    manager
        .installer
        .install_package(&verified, &bytes, &initial)
        .unwrap();
    let revision = manager.installer.records().unwrap().revision;
    let operation = uuid::Uuid::new_v4();
    let context = super::super::host::installer::PackageInstallOperationContext {
        cancelled: &cancelled,
        operation_id: operation,
        connector_id: &connector,
        expected_revision: revision,
        accepted_at: 10,
        trusted_plugin_root: &root,
        report_stage: |_| {},
    };
    let prepared = manager
        .installer
        .stage_package(&verified, &bytes, &context)
        .unwrap();
    let outcome = manager
        .installer
        .commit_staged_package_with_publication(
            prepared,
            &cancelled,
            |_| {},
            |_| Err(PluginError::ReleaseRevoked),
        )
        .unwrap();
    assert!(matches!(
        outcome,
        super::super::host::installer::PackageCommitOutcome::SafelyUnpublished(
            PluginError::ReleaseRevoked
        )
    ));
    assert_eq!(manager.installer.records().unwrap().revision, revision);
    let installed = manager.installer.package_records().unwrap().remove(0);
    assert!(manager
        .installer
        .package_path(&installed.release)
        .unwrap()
        .is_dir());
    manager
        .installer
        .verify_package_record(&installed, &*manager.market)
        .unwrap();
}

#[test]
fn committed_record_followed_by_save_error_is_unknown_and_never_compensatable() {
    let (directory, manager, verified, bytes, root) = setup(false);
    let connector = format!("ci_{}", "6".repeat(32));
    let operation = uuid::Uuid::new_v4();
    let cancelled = AtomicBool::new(false);
    let context = super::super::host::installer::PackageInstallOperationContext {
        cancelled: &cancelled,
        operation_id: operation,
        connector_id: &connector,
        expected_revision: 1,
        accepted_at: 10,
        trusted_plugin_root: &root,
        report_stage: |_| {},
    };
    let prepared = manager
        .installer
        .stage_package(&verified, &bytes, &context)
        .unwrap();
    let outcome = manager.installer.commit_staged_package_with_publication(
        prepared,
        &cancelled,
        |_| {},
        |save| {
            save()?;
            Err(PluginError::StorageUnavailable)
        },
    );
    assert!(matches!(outcome, Err(PluginError::StorageUnavailable)));
    assert_eq!(manager.installer.records().unwrap().revision, 2);
    let installed = manager.installer.package_records().unwrap().remove(0);
    manager
        .installer
        .verify_package_record(&installed, &*manager.market)
        .unwrap();
    let journal: serde_json::Value = super::super::host::snapshot::read_json_snapshot(
        &directory
            .path()
            .join("journals")
            .join(format!("{operation}.jsonl")),
        None,
        1024 * 1024,
        48 * 1024 * 1024,
    )
    .unwrap()
    .unwrap();
    assert_eq!(
        journal["phase"], "publishing",
        "a real committed Store cannot be reported as safely unpublished"
    );
}

#[cfg(windows)]
#[tokio::test]
async fn readonly_plugin_projection_does_not_open_locked_runtime_but_prepare_and_mutation_stay_strict(
) {
    use std::os::windows::fs::OpenOptionsExt;
    let (_directory, manager) = installed_toggle_fixture();
    let record = manager.installer.package_records().unwrap().remove(0);
    let configuration = manager.get_configuration("fixture-engineering").unwrap();
    let revision = manager.installer.records().unwrap().revision;
    let before = serde_json::to_value(
        manager
            .installer
            .configuration("fixture-engineering")
            .unwrap(),
    )
    .unwrap();
    let locked = std::fs::OpenOptions::new()
        .read(true)
        .share_mode(0)
        .open(
            manager
                .installer
                .package_path(&record.release)
                .unwrap()
                .join("runtime/python/python.exe"),
        )
        .unwrap();
    let full = PluginManager::verify_shared_package(&manager.installer, &manager.market, &record);
    let view = manager.get("fixture-engineering");
    let settings = manager.get_configuration("fixture-engineering");
    let list = manager.list();
    let prepare = manager
        .ensure_provider("fixture-engineering", &configuration)
        .await;
    let mutate = manager
        .set_enabled(super::super::commands::SetPluginEnabledRequestV1 {
            package_id: "fixture-engineering".into(),
            expected_revision: revision,
            request_id: uuid::Uuid::new_v4(),
            enabled: false,
        })
        .await;
    drop(locked);
    assert!(matches!(
        manager.ensure_provider("fixture-engineering", &configuration).await,
        Err(PluginError::StorageUnavailable)
    ), "automatic reconciliation must retain a non-transport failure until explicit retry or relevant configuration change");
    assert!(
        matches!(full, Err(PluginError::StorageUnavailable)),
        "controlled exclusive runtime lock must really deny complete package validation"
    );
    assert!(
        view.is_ok(),
        "metadata projection must not open an unrelated runtime payload: {view:?}"
    );
    assert!(
        settings.is_ok(),
        "configuration projection must not open runtime: {:?}",
        settings.as_ref().err()
    );
    assert!(list.is_ok());
    let view = view.unwrap();
    assert!(!view.mcp_ready && !view.engineering_ready);
    assert!(matches!(prepare, Err(PluginError::StorageUnavailable)));
    assert!(matches!(mutate, Err(PluginError::StorageUnavailable)));
    assert_eq!(manager.installer.records().unwrap().revision, revision);
    assert_eq!(
        serde_json::to_value(
            manager
                .installer
                .configuration("fixture-engineering")
                .unwrap()
        )
        .unwrap(),
        before
    );
    assert!(manager.owned_managed.lock().unwrap().is_empty());
    assert!(manager.operation_tasks.lock().unwrap().is_empty());
}

#[test]
fn readonly_plugin_projection_rejects_each_tampered_signed_metadata_member() {
    for target in [
        "files.json",
        "plugin.json",
        "configuration.schema.json",
        "tool-preview.json",
    ] {
        let (_directory, manager) = installed_toggle_fixture();
        let record = manager.installer.package_records().unwrap().remove(0);
        let path = manager
            .installer
            .package_path(&record.release)
            .unwrap()
            .join(target);
        let mut bytes = std::fs::read(&path).unwrap();
        bytes.push(b' ');
        std::fs::write(path, bytes).unwrap();
        assert!(manager.get("fixture-engineering").is_err(), "{target}");
        assert!(
            manager.get_configuration("fixture-engineering").is_err(),
            "{target}"
        );
        assert!(manager.list().is_err(), "{target}");
        assert!(manager.owned_managed.lock().unwrap().is_empty());
        assert!(manager.operation_tasks.lock().unwrap().is_empty());
    }
}

#[test]
fn readonly_plugin_projection_rechecks_revocation_after_secret_presence() {
    use super::super::host::secrets::{
        CredentialReference, CredentialSlotRecord, CredentialValue, PluginSecretStore,
    };
    struct PresenceBarrier {
        entered: std::sync::mpsc::Sender<()>,
        release: std::sync::Mutex<std::sync::mpsc::Receiver<()>>,
    }
    impl PluginSecretStore for PresenceBarrier {
        fn read_target(&self, _: &str) -> Result<Option<CredentialValue>, PluginError> {
            self.entered
                .send(())
                .map_err(|_| PluginError::StorageUnavailable)?;
            self.release
                .lock()
                .unwrap()
                .recv_timeout(std::time::Duration::from_secs(10))
                .map_err(|_| PluginError::StorageUnavailable)?;
            Ok(None)
        }

        fn write_target(
            &self,
            target: &str,
            value: &crate::plugins::host::secrets::CredentialValue,
        ) -> Result<(), crate::plugins::host::types::PluginError> {
            self.write(target, value)
        }
        fn delete_target(
            &self,
            target: &str,
        ) -> Result<(), crate::plugins::host::types::PluginError> {
            self.delete(target)
        }
    }
    impl PresenceBarrier {
        fn write(&self, _: &str, _: &CredentialValue) -> Result<(), PluginError> {
            Err(PluginError::UnsupportedOperation)
        }
        fn delete(&self, _: &str) -> Result<(), PluginError> {
            Err(PluginError::UnsupportedOperation)
        }
    }

    for configuration_only in [true, false] {
        let (_directory, mut manager, verified, bytes, root) =
            setup_package(false, "fixture-engineering", true);
        manager
            .installer
            .install_package(
                &verified,
                &bytes,
                &super::super::host::installer::PackageInstallOperationContext {
                    cancelled: &AtomicBool::new(false),
                    operation_id: uuid::Uuid::new_v4(),
                    connector_id: &format!("ci_{}", "6".repeat(32)),
                    expected_revision: 1,
                    accepted_at: 10,
                    trusted_plugin_root: &root,
                    report_stage: |_| {},
                },
            )
            .unwrap();
        let manifest = super::super::host::manifest::parse_plugin_manifest(&root).unwrap();
        let field = manifest.native.as_ref().unwrap().secret_slots[0]
            .field_id
            .clone();
        let target = format!(
            "plugin-runtime/slot/{}",
            sha256(
                &canonical_bytes(&serde_json::json!([
                    OFFICIAL_REPOSITORY,
                    "fixture-engineering",
                    field
                ]))
                .unwrap()
            )
            .trim_start_matches("sha256:")
        );
        let revision = manager.installer.records().unwrap().revision;
        manager
            .installer
            .mutate_configuration(
                "fixture-engineering",
                revision,
                0,
                |configuration, persist| {
                    configuration.revision = 1;
                    configuration.slots.push(CredentialSlotRecord {
                        field_id: field,
                        reference: CredentialReference::StableSlot(target),

                        revision: 1,
                        pending_revision: None,
                        verified_revision: None,
                        verified_resource_revision: None,
                        observed_presence: Some(false),
                    });
                    persist(configuration)
                },
            )
            .unwrap();
        let (entered_tx, entered_rx) = std::sync::mpsc::channel();
        let (release_tx, release_rx) = std::sync::mpsc::channel();
        let owner = Arc::get_mut(&mut manager).unwrap();
        owner.packages.credentials = Arc::new(PresenceBarrier {
            entered: entered_tx,
            release: std::sync::Mutex::new(release_rx),
        });
        owner.packages.dlubal_rfem = Arc::new(dlubal_rfem::SoftwareDetector::new([0; 32]));
        let reader = manager.clone();
        let worker = std::thread::spawn(move || {
            if configuration_only {
                reader.get_configuration("fixture-engineering").map(|_| ())
            } else {
                reader.get("fixture-engineering").map(|_| ())
            }
        });
        let entered = entered_rx.recv_timeout(std::time::Duration::from_secs(10));
        if entered.is_ok() {
            let record = manager.installer.package_records().unwrap().remove(0);
            let mut revoked = record.original_receipt;
            revoked.revoked = true;
            revoked.signature = SigningKey::from_bytes(&[9; 32])
                .sign(&revoked.signing_bytes().unwrap())
                .to_bytes()
                .iter()
                .map(|v| format!("{v:02x}"))
                .collect();
            let mut files = market_files(revoked, &bytes, 2, vec![]);
            files.remove(MARKET_PATH);
            assert!(manager
                .market
                .refresh_tree(&OfficialSourceV1::approved(), &"2".repeat(40), files, 11)
                .is_err());
        }
        let _ = release_tx.send(());
        let result = worker.join().unwrap();
        assert!(entered.is_ok(), "real presence read must reach barrier");
        assert!(
            matches!(result, Err(PluginError::ReleaseRevoked)),
            "fresh revocation must reject projection: {result:?}"
        );
        assert!(manager.owned_managed.lock().unwrap().is_empty());
    }
}

// Production Agent control routes and original 30s Host TTL; no vendor calls.
#[tokio::test(flavor = "current_thread")]
async fn slow_reconciliation_preserves_host_lease_and_original_maintenance() {
    let (_directory, manager, _record, _owned) = managed_connection_policy_fixture(None);
    let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
    let maintenance = manager
        .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "configure")
        .await
        .unwrap();
    let revision = manager.published_revision.load(Ordering::Acquire);
    let record = manager.installer.package_records().unwrap().remove(0);
    let installer = manager.installer.clone();
    let market = manager.market.clone();
    let polls = AtomicU64::new(0);
    let elapsed = std::time::Instant::now();
    let result = manager
        .await_reconciliation(async {
            let _mutation = manager.mutation.lock().await;
            polls.fetch_add(1, Ordering::SeqCst);
            tokio::task::spawn_blocking(move || {
                PluginManager::verify_shared_package_scan(&installer, &market, &record, || {
                    std::thread::sleep(std::time::Duration::from_secs(33));
                    installer.verify_package_directory(
                        &installer.package_path(&record.release)?,
                        &record,
                    )
                })
            })
            .await
            .map_err(|_| PluginError::StorageUnavailable)??;
            maintenance.finish("compensated").await
        })
        .await;
    let same_revision = manager.published_revision.load(Ordering::Acquire) == revision;
    drop(stdin);
    child.wait().await.unwrap();
    assert!(elapsed.elapsed() >= std::time::Duration::from_secs(33));
    assert_eq!(
        polls.load(Ordering::SeqCst),
        1,
        "reconciliation must never restart"
    );
    assert!(
        same_revision,
        "liveness must not publish a replacement snapshot"
    );
    assert!(
        result.is_ok(),
        "original maintenance must finish after slow reconciliation: {result:?}"
    );
}

#[tokio::test(flavor = "current_thread")]
async fn intent_scan_yields_to_same_runtime_liveness() {
    let (_directory, manager, _record, _owned) = managed_connection_policy_fixture(None);
    let revision = manager.installer.records().unwrap().revision;
    let heartbeat = Arc::new(AtomicBool::new(false));
    let observed = heartbeat.clone();
    let task = tokio::spawn(async move {
        tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        observed.store(true, Ordering::SeqCst);
    });
    tokio::task::yield_now().await;
    let result = manager
        .validate_intent_scan(
            "fixture-engineering",
            revision,
            uuid::Uuid::new_v4(),
            || {
                std::thread::sleep(std::time::Duration::from_millis(150));
                Ok(())
            },
        )
        .await;
    let progressed = heartbeat.load(Ordering::SeqCst);
    task.await.unwrap();
    result.unwrap();
    assert!(
        progressed,
        "trust scan must leave the async owner available for liveness"
    );
}

#[tokio::test]
async fn intent_scan_rechecks_store_revision_after_blocking_work() {
    let (_directory, manager, _record, _owned) = managed_connection_policy_fixture(None);
    let revision = manager.installer.records().unwrap().revision;
    let installer = manager.installer.clone();
    let market = manager.market.clone();
    let result = manager
        .validate_intent_scan(
            "fixture-engineering",
            revision,
            uuid::Uuid::new_v4(),
            move || {
                installer.set_package_enabled("fixture-engineering", revision, false, &*market)?;
                Ok(())
            },
        )
        .await;
    assert!(
        matches!(result, Err(PluginError::RevisionConflict)),
        "late scan result must not authorize a changed Store: {result:?}"
    );
}

#[tokio::test]
async fn reconciliation_continues_while_its_publication_lock_is_held() {
    let (_directory, manager, _record, _owned) = managed_connection_policy_fixture(None);
    let completed = tokio::time::timeout(
        std::time::Duration::from_secs(14),
        manager.await_reconciliation(async {
            let _publication = manager.snapshot_publish.lock().await;
            tokio::time::sleep(std::time::Duration::from_secs(11)).await;
            42
        }),
    )
    .await;
    assert_eq!(
        completed.unwrap(),
        42,
        "tick must skip a publication owned by the pinned future"
    );
}

#[tokio::test]
async fn reconciliation_is_not_cancelled_by_failed_liveness() {
    let (_directory, manager, record, owned) = managed_connection_policy_fixture(None);
    let owned = Arc::new(owned);
    owned.attached_revision.store(1, Ordering::Release);
    manager
        .owned_managed
        .lock()
        .unwrap()
        .insert(record.connector_instance_id, owned.clone());
    manager.published_revision.store(1, Ordering::Release);
    let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
    drop(listener);
    *manager.agent.write().await = Some(Arc::new(
        AgentPluginClient::new(&endpoint, "fixture-control-0123456789abcdef".into()).unwrap(),
    ));
    let completed = manager
        .await_reconciliation(async {
            tokio::time::sleep(std::time::Duration::from_secs(11)).await;
            42
        })
        .await;
    assert_eq!(
        completed, 42,
        "a failed tick cannot drop unsettled maintenance"
    );
    assert_eq!(
        owned.attached_revision.load(Ordering::Acquire),
        0,
        "the failed tick must run and withdraw attachment evidence"
    );
}

#[tokio::test]
async fn intent_scan_preserves_full_installed_directory_verification() {
    let (_directory, manager, record, _owned) = managed_connection_policy_fixture(None);
    let revision = manager.installer.records().unwrap().revision;
    manager
        .validate_intent("fixture-engineering", revision, uuid::Uuid::new_v4())
        .await
        .unwrap();
    let installed = manager.installer.package_path(&record.release).unwrap();
    std::fs::write(
        installed.join("runtime/python/python.exe"),
        b"tampered installed runtime",
    )
    .unwrap();
    let rejected = manager
        .validate_intent("fixture-engineering", revision, uuid::Uuid::new_v4())
        .await;
    assert!(
        rejected.is_err(),
        "async intent must still verify signed installed bytes"
    );
}

// T32: real installed synthetic artifact and production Agent control handlers.
// The recovered generation is explicit test journal evidence, never a vendor run.
#[derive(Default)]
struct ColdProbeCredentials(AtomicU64);
impl super::super::host::secrets::PluginSecretStore for ColdProbeCredentials {
    fn read_target(
        &self,
        target: &str,
    ) -> Result<
        Option<crate::plugins::host::secrets::CredentialValue>,
        crate::plugins::host::types::PluginError,
    > {
        self.read(target)
    }
    fn write_target(
        &self,
        target: &str,
        value: &crate::plugins::host::secrets::CredentialValue,
    ) -> Result<(), crate::plugins::host::types::PluginError> {
        self.write(target, value)
    }
    fn delete_target(&self, target: &str) -> Result<(), crate::plugins::host::types::PluginError> {
        self.delete(target)
    }
}
impl ColdProbeCredentials {
    fn read(
        &self,
        _: &str,
    ) -> Result<Option<super::super::host::secrets::CredentialValue>, PluginError> {
        self.0.fetch_add(1, Ordering::SeqCst);
        Ok(None)
    }
    fn write(
        &self,
        _: &str,
        _: &super::super::host::secrets::CredentialValue,
    ) -> Result<(), PluginError> {
        self.0.fetch_add(1, Ordering::SeqCst);
        Err(PluginError::UnsupportedOperation)
    }
    fn delete(&self, _: &str) -> Result<(), PluginError> {
        self.0.fetch_add(1, Ordering::SeqCst);
        Err(PluginError::UnsupportedOperation)
    }
}

fn cold_probe_installed_fixture(
    marker: Option<&str>,
) -> (
    tempfile::TempDir,
    Arc<PluginManager>,
    Arc<ColdProbeCredentials>,
) {
    let archive = PathBuf::from(
        std::env::var_os("HOST_COLD_PROBE_ARTIFACT_ARCHIVE")
            .expect("explicit internal fixture artifact"),
    );
    let bytes = std::fs::read(&archive).unwrap();
    let mut candidate: serde_json::Value = serde_json::from_slice(
        &std::fs::read(archive.parent().unwrap().join("unsigned-receipt.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(candidate["archive"]["sha256"], sha256(&bytes));
    assert_eq!(candidate["archive"]["byteLength"], bytes.len() as u64);
    candidate["archive"]["url"] = serde_json::json!("https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-fixture-engineering-v0.1.0/fixture-engineering-0.1.0-windows-x86_64-fixture-engineering-1.zip");
    candidate["publisherKeyId"] = serde_json::json!("fixture");
    candidate["notBefore"] = serde_json::json!(1);
    candidate["expiresAt"] = serde_json::json!(9999);
    candidate["signature"] = serde_json::json!("");
    let mut receipt: super::super::host::catalog::SignedReleaseV1 =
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
                release_packages: BTreeSet::from(["fixture-engineering".into()]),
                marketplace_packages: BTreeSet::from(["fixture-engineering".into()]),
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
    let credentials = Arc::new(ColdProbeCredentials::default());
    let owner = Arc::get_mut(&mut manager).unwrap();
    owner.packages.credentials = credentials.clone();
    owner.packages.dlubal_rfem = Arc::new(dlubal_rfem::SoftwareDetector::new([0; 32]));
    let mut zip = zip::ZipArchive::new(Cursor::new(&bytes)).unwrap();
    let mut root = Vec::new();
    zip.by_name("plugin.json")
        .unwrap()
        .read_to_end(&mut root)
        .unwrap();
    let connector = format!("ci_{}", "c".repeat(32));
    manager
        .installer
        .install_package(
            &verified,
            &bytes,
            &super::super::host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let journal = directory.path().join("installations.jsonl");
    let content = std::fs::read_to_string(&journal).unwrap();
    let mut lines: Vec<String> = content.lines().map(str::to_owned).collect();
    let mut last: serde_json::Value = serde_json::from_str(lines.last().unwrap()).unwrap();
    last["payload"]["installations"][0]["record"]["generation"] = serde_json::json!(7);
    last["payloadSha256"] = serde_json::json!(sha256(&canonical_bytes(&last["payload"]).unwrap()));
    *lines.last_mut().unwrap() = String::from_utf8(canonical_bytes(&last).unwrap()).unwrap();
    std::fs::write(&journal, format!("{}\n", lines.join("\n"))).unwrap();
    let data = manager
        .installer
        .prepare_resource_data_directory(&connector)
        .unwrap();
    if let Some(state) = marker {
        std::fs::write(
            data.join("observation-state.json"),
            serde_json::to_vec(&serde_json::json!({"state":state})).unwrap(),
        )
        .unwrap();
    }
    assert_eq!(
        manager.installer.package_records().unwrap()[0].generation,
        7
    );
    assert!(manager.owned_managed.lock().unwrap().is_empty());
    (directory, manager, credentials)
}

#[cfg(windows)]
#[tokio::test(flavor = "current_thread")]
#[ignore = "requires HOST_COLD_PROBE_ARTIFACT_ARCHIVE internal synthetic artifact"]
async fn cold_probe_idle_without_key_grants_original_configure_and_publishes_no_connector() {
    let (_directory, manager, credentials) = cold_probe_installed_fixture(Some("idle"));
    let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
    let operation = uuid::Uuid::new_v4();
    let result = manager
        .acquire_resource_maintenance("fixture-engineering", operation, "configure")
        .await;
    let error = result.as_ref().err().cloned();
    if let Ok(grant) = result {
        assert_eq!(
            serde_json::to_value(&grant.request).unwrap()["operationId"],
            operation.to_string()
        );
        grant.finish("compensated").await.unwrap();
    }
    drop(stdin);
    child.wait().await.unwrap();
    assert_eq!(
        credentials.0.load(Ordering::SeqCst),
        0,
        "cold observation must never access Credential Manager adapter"
    );
    assert!(
        error.is_none(),
        "fresh idle cold probe must authorize the original maintenance: {error:?}"
    );
    let (snapshots, server) = super::process_test_fixture::agent(&manager).await;
    manager.publish_snapshot().await.unwrap();
    let snapshot = snapshots.lock().unwrap().last().unwrap().clone();
    server.abort();
    assert_eq!(snapshot["connectors"], serde_json::json!([]));
    let observations = snapshot["executionObservations"].as_array().unwrap();
    assert_eq!(observations.len(), 1);
    assert_eq!(observations[0]["generation"], 7);
    assert_eq!(observations[0]["state"], "idle");
    assert!(observations[0]["sequence"].as_u64().unwrap() > 0);
    assert_eq!(observations[0]["ageMilliseconds"], 0);
    let installed = manager.installer.package_records().unwrap().remove(0);
    assert_eq!(
        observations[0]["resource"],
        manager.installed_resource(&installed).unwrap()
    );
    manager.shutdown().await;
}

#[cfg(windows)]
#[tokio::test(flavor = "current_thread")]
#[ignore = "requires HOST_COLD_PROBE_ARTIFACT_ARCHIVE internal synthetic artifact"]
async fn cold_probe_unknown_or_missing_marker_protects_maintenance_without_credentials() {
    for marker in [Some("unknown"), None] {
        let (_directory, manager, credentials) = cold_probe_installed_fixture(marker);
        let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
        let result = manager
            .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "configure")
            .await;
        let error = result.as_ref().err().cloned();
        if let Ok(grant) = result {
            grant.finish("compensated").await.unwrap();
        }
        manager.shutdown().await;
        drop(stdin);
        child.wait().await.unwrap();
        assert_eq!(
            error,
            Some(PluginError::PluginBusy),
            "unknown synthetic journal must protect maintenance"
        );
        assert_eq!(credentials.0.load(Ordering::SeqCst), 0);
        assert!(manager.owned_managed.lock().unwrap().is_empty());
    }
}

#[tokio::test]
async fn cold_completion_cannot_overtake_in_progress_snapshot() {
    use super::super::host::agent_contract_validation::decode_private_control;
    // The existing publication mutex represents the interval from observation
    // sampling through replace ACK. No process/idle/credential proof is asserted.
    let (_directory, manager, record, _owned) = managed_connection_policy_fixture(None);
    let (captured, server) =
        super::process_test_fixture::agent_with_maintenance_capture(&manager, "granted", true)
            .await;
    let operation = uuid::Uuid::new_v4();
    let resource = manager.installed_resource(&record).unwrap();
    let request = decode_private_control(
        &serde_json::to_vec(&serde_json::json!({"operationId":operation,
            "resource":resource,"expectedRevision":1,"action":"configure"}))
        .unwrap(),
    )
    .unwrap();
    let agent = manager.agent.read().await.clone().unwrap();
    let decision = agent.request_maintenance(&request).await.unwrap();
    let owner = Arc::new(Mutex::new(ColdResourceObservation {
        native_lease_generation: None,
        publication: manager.snapshot_publish.clone(),
        resource,
        generation: 1,
        candidate: None,
        terminal: None,
        maintenance_operation: Some(operation),
        pending_completion: None,
    }));
    let grant = ResourceMaintenance {
        verification_owner: None,
        verification_completion: Arc::new(StdMutex::new(None)),
        agent,
        request,
        decision,
        cold_observation: Some(owner.clone()),
    };
    captured.lock().unwrap().clear();
    let publication = manager.snapshot_publish.lock().await;
    let mut completion = Box::pin(grant.finish_checked("completed"));
    let early = tokio::time::timeout(std::time::Duration::from_millis(300), &mut completion).await;
    let overtook = early.is_ok();
    let while_publishing = captured.lock().unwrap().len();
    drop(publication);
    let result = match early {
        Ok(result) => result,
        Err(_) => completion.await,
    };
    let repeated = grant.finish_checked("completed").await;
    server.abort();
    let _ = server.await;
    assert!(
        result.is_ok(),
        "completion must finish after publication releases"
    );
    assert!(
        !overtook,
        "cold completion must wait for snapshot replace ACK"
    );
    assert_eq!(
        while_publishing, 0,
        "no completion may reach Agent before snapshot ACK"
    );
    assert!(owner.lock().await.maintenance_operation.is_none());
    assert!(
        repeated.is_ok(),
        "a settled original operation must still query its exact Agent receipt"
    );
}

#[tokio::test]
async fn cold_completion_rejection_recovers_lease_then_refreshes_only_original_terminal() {
    use super::super::host::{
        agent_contract_validation::decode_private_control,
        runtime::{ExecutionState, ProviderExecutionViewV1},
    };
    // Routing fault injection only. Actual Agent clock/authority checks are
    // exercised separately; this fixture supplies no real terminal/process proof.
    let (_directory, manager, record, _owned) = managed_connection_policy_fixture(None);
    let (captured, server) = super::process_test_fixture::agent_with_completion_rejections(
        &manager, "granted", true, false, false, None, 3,
    )
    .await;
    let operation = uuid::Uuid::new_v4();
    let resource = manager.installed_resource(&record).unwrap();
    let request = decode_private_control(
        &serde_json::to_vec(&serde_json::json!({"operationId":operation,
            "resource":resource,"expectedRevision":1,"action":"configure"}))
        .unwrap(),
    )
    .unwrap();
    let agent = manager.agent.read().await.clone().unwrap();
    let decision = agent.request_maintenance(&request).await.unwrap();
    let owner = Arc::new(Mutex::new(ColdResourceObservation {
        native_lease_generation: None,
        publication: manager.snapshot_publish.clone(),
        resource: resource.clone(),
        generation: 1,
        candidate: None,
        terminal: Some(ProviderExecutionViewV1 {
            generation: 1,
            sequence: 1,
            state: ExecutionState::Idle,
        }),
        maintenance_operation: Some(operation),
        pending_completion: None,
    }));
    manager
        .cold_observations
        .lock()
        .unwrap()
        .insert(record.connector_instance_id.clone(), owner.clone());
    let grant = ResourceMaintenance {
        verification_owner: None,
        verification_completion: Arc::new(StdMutex::new(None)),
        agent,
        request,
        decision,
        cold_observation: Some(owner.clone()),
    };
    captured.lock().unwrap().clear();
    let initial = grant.finish_checked("completed").await;
    let original = serde_json::to_value(grant.completion("completed").unwrap()).unwrap();
    manager
        .save_configuration(
            "fixture-engineering",
            manager.installer.records().unwrap().revision,
            serde_json::json!({}),
        )
        .unwrap();
    let recovered = manager.publish_snapshot().await;
    let trace = captured.lock().unwrap().clone();
    server.abort();
    let _ = server.await;
    assert_eq!(initial.err(), Some(PluginError::AttachmentRejected));
    assert!(
        recovered.is_ok(),
        "bounded recovery must settle the exact original completion: {recovered:?}"
    );
    let completions: Vec<_> = trace
        .iter()
        .filter_map(|event| event.get("maintenance"))
        .filter(|value| value.get("observed").is_some())
        .collect();
    assert_eq!(
        completions.len(),
        4,
        "one original failure and at most three exact receipt attempts"
    );
    assert!(completions.iter().all(|value| **value == original));
    let snapshots: Vec<_> = trace
        .iter()
        .filter(|event| event.get("executionObservations").is_some())
        .collect();
    assert_eq!(snapshots.len(), 3);
    let has_old = |snapshot: &serde_json::Value| {
        snapshot["executionObservations"]
            .as_array()
            .unwrap()
            .iter()
            .any(|observation| observation["resource"] == resource)
    };
    assert!(
        !has_old(snapshots[0]),
        "lease recovery must not submit a possibly completed obsolete resource"
    );
    assert!(
        has_old(snapshots[1]),
        "only original-grant validated terminal refresh may settle stale observation"
    );
    assert!(
        !has_old(snapshots[2]),
        "settled obsolete resource must disappear"
    );
    assert!(owner.lock().await.maintenance_operation.is_none());
}

#[tokio::test]
async fn refused_cold_completion_retains_owner_without_blocking_normal_publication() {
    use super::super::host::agent_contract_validation::decode_private_control;
    // A refusal is not an idle receipt. Exercise the real Host publication
    // path while the control fixture refuses every exact completion attempt.
    let (_directory, manager, record, _owned) = managed_connection_policy_fixture(None);
    let (captured, server) = super::process_test_fixture::agent_with_completion_rejections(
        &manager,
        "granted",
        true,
        false,
        false,
        None,
        usize::MAX,
    )
    .await;
    let operation = uuid::Uuid::new_v4();
    let resource = manager.installed_resource(&record).unwrap();
    let request = decode_private_control(
        &serde_json::to_vec(&serde_json::json!({"operationId":operation,
            "resource":resource,"expectedRevision":1,"action":"configure"}))
        .unwrap(),
    )
    .unwrap();
    let agent = manager.agent.read().await.clone().unwrap();
    let decision = agent.request_maintenance(&request).await.unwrap();
    let owner = Arc::new(Mutex::new(ColdResourceObservation {
        native_lease_generation: None,
        publication: manager.snapshot_publish.clone(),
        resource: resource.clone(),
        generation: 1,
        candidate: None,
        terminal: None,
        maintenance_operation: Some(operation),
        pending_completion: None,
    }));
    manager
        .cold_observations
        .lock()
        .unwrap()
        .insert(record.connector_instance_id.clone(), owner.clone());
    let grant = ResourceMaintenance {
        verification_owner: None,
        verification_completion: Arc::new(StdMutex::new(None)),
        agent,
        request,
        decision,
        cold_observation: Some(owner.clone()),
    };
    assert_eq!(
        grant.finish_checked("completed").await.err(),
        Some(PluginError::AttachmentRejected)
    );
    let original = serde_json::to_value(grant.completion("completed").unwrap()).unwrap();
    captured.lock().unwrap().clear();
    let published = manager.publish_snapshot().await;
    server.abort();
    let _ = server.await;
    let retained = owner.lock().await;
    assert_eq!(retained.maintenance_operation, Some(operation));
    assert_eq!(retained.resource, resource);
    assert_eq!(
        serde_json::to_value(&retained.pending_completion.as_ref().unwrap().completion).unwrap(),
        original
    );
    assert!(
        published.is_ok(),
        "an unsettled resource must not abort an independent inventory publication: {published:?}"
    );
    let trace = captured.lock().unwrap();
    let snapshots: Vec<_> = trace
        .iter()
        .filter(|v| v.get("installations").is_some())
        .collect();
    assert!(!snapshots.is_empty());
    assert!(snapshots
        .iter()
        .all(|v| v["installations"].as_array().unwrap().len() == 1));
    assert!(
        snapshots
            .iter()
            .all(|v| v["executionObservations"] == serde_json::json!([])),
        "no terminal proof may be invented"
    );
    let completions: Vec<_> = trace
        .iter()
        .filter_map(|v| v.get("maintenance"))
        .filter(|v| v.get("observed").is_some())
        .collect();
    assert_eq!(
        completions.len(),
        3,
        "bounded original receipt recovery only"
    );
    assert!(completions.iter().all(|v| **v == original));
}

// Transport fault only: the initial grant/probe is real; the loopback server below
// simulates a completed receipt whose acknowledgement cannot be delivered. It does
// not prove that a real Agent popped a maintenance scope (Agent tests own that).
#[cfg(windows)]
#[tokio::test(flavor = "current_thread")]
#[ignore = "requires HOST_COLD_PROBE_ARTIFACT_ARCHIVE internal synthetic artifact"]
async fn cold_probe_lost_completion_ack_retries_exact_receipt_before_any_new_snapshot() {
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    let (_directory, manager, credentials) = cold_probe_installed_fixture(Some("idle"));
    let (mut child, stdin) = super::process_test_fixture::live_control_agent(&manager).await;
    let mut grant = manager
        .acquire_resource_maintenance("fixture-engineering", uuid::Uuid::new_v4(), "configure")
        .await
        .unwrap();
    let expected_completion = serde_json::to_value(grant.completion("completed").unwrap()).unwrap();
    let obsolete_resource = expected_completion["resource"].clone();
    let receipt = serde_json::to_value(&grant.decision).unwrap();
    let host = manager.host_generation.clone();
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
    let trace = Arc::new(StdMutex::new(Vec::<(String, serde_json::Value)>::new()));
    let captured = trace.clone();
    let server = tokio::spawn(async move {
        let mut completions = 0;
        // Fixed bound, sequential connections, and aborted/joined below on completion.
        for _ in 0..12 {
            let (mut stream, _) =
                tokio::time::timeout(std::time::Duration::from_secs(60), listener.accept())
                    .await
                    .unwrap()
                    .unwrap();
            let mut bytes = Vec::new();
            let (path, end, length) = loop {
                let mut block = [0u8; 4096];
                let count = tokio::time::timeout(
                    std::time::Duration::from_secs(5),
                    stream.read(&mut block),
                )
                .await
                .unwrap()
                .unwrap();
                if count == 0 {
                    return;
                }
                bytes.extend_from_slice(&block[..count]);
                assert!(bytes.len() <= 1024 * 1024);
                if let Some(end) = bytes.windows(4).position(|v| v == b"\r\n\r\n") {
                    let header = String::from_utf8_lossy(&bytes[..end]);
                    let path = header
                        .lines()
                        .next()
                        .unwrap()
                        .split_whitespace()
                        .nth(1)
                        .unwrap()
                        .to_owned();
                    let length = header
                        .lines()
                        .find_map(|line| {
                            line.to_ascii_lowercase()
                                .strip_prefix("content-length:")
                                .map(|v| v.trim().parse::<usize>().unwrap())
                        })
                        .unwrap_or(0);
                    break (path, end + 4, length);
                }
            };
            assert!(length <= 1024 * 1024);
            while bytes.len() < end + length {
                let mut block = [0u8; 4096];
                let count = tokio::time::timeout(
                    std::time::Duration::from_secs(5),
                    stream.read(&mut block),
                )
                .await
                .unwrap()
                .unwrap();
                if count == 0 {
                    return;
                }
                bytes.extend_from_slice(&block[..count]);
            }
            let body: serde_json::Value =
                serde_json::from_slice(&bytes[end..end + length]).unwrap();
            captured.lock().unwrap().push((path.clone(), body.clone()));
            let (status, response) = if path
                == "/plugin-runtime/packages/fixture-engineering/maintenance"
            {
                completions += 1;
                if completions <= 2 {
                    (
                        "503 Service Unavailable",
                        serde_json::json!({"error":{"category":"ackTransportUnavailable"}}),
                    )
                } else {
                    ("200 OK", receipt.clone())
                }
            } else {
                (
                    "200 OK",
                    serde_json::json!({"schemaVersion":1,"hostGeneration":host,"revision":body["revision"].as_u64().unwrap_or(1),"leaseActive":true,"connectors":[]}),
                )
            };
            let response = serde_json::to_vec(&response).unwrap();
            stream.write_all(format!("HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",response.len()).as_bytes()).await.unwrap();
            stream.write_all(&response).await.unwrap();
        }
    });
    let transport = Arc::new(
        AgentPluginClient::new(
            &endpoint,
            "cold-completion-transport-0123456789abcdef".into(),
        )
        .unwrap(),
    );
    grant.agent = transport.clone();
    *manager.agent.write().await = Some(transport);
    let first = grant.finish_checked("completed").await;
    // Ordinary revision transition stands in for an updated resource; no Key or CM.
    manager
        .save_configuration(
            "fixture-engineering",
            manager.installer.records().unwrap().revision,
            serde_json::json!({}),
        )
        .unwrap();
    let failed_retry = manager.publish_snapshot().await;
    let during_failure = trace.lock().unwrap().clone();
    let recovered = manager.publish_snapshot().await;
    let final_trace = trace.lock().unwrap().clone();
    server.abort();
    let _ = server.await;
    *manager.agent.write().await = None;
    manager.shutdown().await;
    drop(stdin);
    child.wait().await.unwrap();
    assert!(
        first.is_err(),
        "simulated lost ACK must reach the production transport failure"
    );
    assert!(
        failed_retry.is_err(),
        "failed completion replay must prevent publication"
    );
    assert_eq!(
        during_failure.len(),
        2,
        "only the initial completion and exact replay may reach transport before acknowledgement"
    );
    for (path, body) in &during_failure {
        assert_eq!(
            path,
            "/plugin-runtime/packages/fixture-engineering/maintenance"
        );
        assert_eq!(body, &expected_completion, "completion replay must retain original operation, resource, revision and observed outcome");
    }
    assert!(
        recovered.is_ok(),
        "acknowledged original receipt must unblock publication: {recovered:?}"
    );
    let completions: Vec<_> = final_trace
        .iter()
        .filter(|(path, _)| path.ends_with("/maintenance"))
        .collect();
    assert_eq!(completions.len(), 3);
    assert!(completions
        .iter()
        .all(|(_, body)| body == &expected_completion));
    let snapshot_index = final_trace
        .iter()
        .position(|(path, _)| path == "/plugin-runtime/host-snapshot")
        .expect("publication resumes after receipt acknowledgement");
    assert_eq!(
        final_trace[..snapshot_index]
            .iter()
            .filter(|(path, _)| path.ends_with("/maintenance"))
            .count(),
        3
    );
    let snapshot = &final_trace[snapshot_index].1;
    assert_eq!(snapshot["connectors"], serde_json::json!([]));
    assert!(
        snapshot["executionObservations"]
            .as_array()
            .unwrap()
            .iter()
            .all(|entry| entry["resource"] != obsolete_resource),
        "completed obsolete resource must not poison the next snapshot"
    );
    assert_eq!(credentials.0.load(Ordering::SeqCst), 0);
}

#[cfg(windows)]
#[tokio::test]
async fn managed_retry_deadline_and_exhaustion_precede_real_artifact_preparation() {
    use std::os::windows::fs::OpenOptionsExt;
    let (_directory, mut manager) = installed_toggle_fixture();
    let configuration = manager.get_configuration("fixture-engineering").unwrap();
    let record = manager.installer.package_records().unwrap().remove(0);
    let context = format!(
        "{}:{}:{}:{}:{}:{:?}:{:?}",
        record.connector_instance_id,
        record.archive_digest,
        record.enabled,
        configuration.revision,
        configuration.effective_resource_revision,
        None::<u64>,
        configuration
            .secret_slots
            .iter()
            .map(|slot| slot.revision)
            .collect::<Vec<_>>()
    );
    let mut retry = super::super::host::runtime::ProviderRetry::default();
    retry.check(&context, std::time::Duration::ZERO).unwrap();
    retry.failed(
        PluginError::ProviderStartFailed,
        std::time::Duration::ZERO,
        200,
    );
    manager
        .provider_retries
        .lock()
        .unwrap()
        .insert("fixture-engineering".into(), retry);
    let locked = std::fs::OpenOptions::new()
        .read(true)
        .share_mode(0)
        .open(
            manager
                .installer
                .package_path(&record.release)
                .unwrap()
                .join("runtime/python/python.exe"),
        )
        .unwrap();
    // A real package-read failure would be StorageUnavailable, so this proves
    // the existing preparation entrypoint did not touch the artifact early.
    assert!(matches!(
        manager
            .ensure_provider("fixture-engineering", &configuration)
            .await,
        Err(PluginError::ProviderStartFailed)
    ));
    Arc::get_mut(&mut manager).unwrap().retry_epoch =
        std::time::Instant::now() - std::time::Duration::from_secs(2);
    assert!(matches!(
        manager
            .ensure_provider("fixture-engineering", &configuration)
            .await,
        Err(PluginError::StorageUnavailable)
    ));
    let mut retry = super::super::host::runtime::ProviderRetry::default();
    retry.check(&context, std::time::Duration::ZERO).unwrap();
    for now in [0, 1, 3, 7, 15, 45] {
        retry.failed(
            PluginError::ProviderStartFailed,
            std::time::Duration::from_secs(now),
            0,
        );
    }
    manager
        .provider_retries
        .lock()
        .unwrap()
        .insert("fixture-engineering".into(), retry);
    Arc::get_mut(&mut manager).unwrap().retry_epoch =
        std::time::Instant::now() - std::time::Duration::from_secs(1000);
    assert!(matches!(
        manager
            .ensure_provider("fixture-engineering", &configuration)
            .await,
        Err(PluginError::ProviderStartFailed)
    ));
    assert!(manager.owned_managed.lock().unwrap().is_empty());
    drop(locked);
}

#[cfg(windows)]
#[tokio::test]
async fn missing_software_is_a_delayed_probe_not_a_permanent_contract_failure() {
    use std::os::windows::fs::OpenOptionsExt;
    // Use the existing complete bootstrap/schema fixture. The smaller toggle
    // fixture intentionally lacks these files and never reaches software admission.
    let (_directory, mut manager, verified, bytes, root) =
        setup_package(false, "dlubal-rfem", false);
    manager
        .installer
        .install_package(
            &verified,
            &bytes,
            &super::super::host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "6".repeat(32)),
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let detector = Arc::new(dlubal_rfem::SoftwareDetector::new([0; 32]));
    *detector.software_evidence.lock().unwrap() = Some(vec![]);
    Arc::get_mut(&mut manager).unwrap().packages.dlubal_rfem = detector;
    let configuration = manager.get_configuration("dlubal-rfem").unwrap();
    assert!(matches!(
        manager.ensure_provider("dlubal-rfem", &configuration).await,
        Err(PluginError::InvalidContract)
    ));
    let view = manager.get("dlubal-rfem").unwrap();
    assert_eq!(
        view.connection_settings.state,
        super::super::host::types::PluginConnectionStateV1::SoftwareUnavailable
    );
    assert_eq!(view.error, None);
    let record = manager.installer.package_records().unwrap().remove(0);
    let locked = std::fs::OpenOptions::new()
        .read(true)
        .share_mode(0)
        .open(
            manager
                .installer
                .package_path(&record.release)
                .unwrap()
                .join("runtime/python/python.exe"),
        )
        .unwrap();
    assert!(matches!(
        manager.ensure_provider("dlubal-rfem", &configuration).await,
        Err(PluginError::InvalidContract)
    ));
    Arc::get_mut(&mut manager).unwrap().retry_epoch =
        std::time::Instant::now() - std::time::Duration::from_secs(7);
    assert!(
        matches!(
            manager.ensure_provider("dlubal-rfem", &configuration).await,
            Err(PluginError::StorageUnavailable)
        ),
        "after the probe delay normal trusted preparation must be retried"
    );
    assert!(manager.owned_managed.lock().unwrap().is_empty());
    drop(locked);
}

#[tokio::test]
async fn incompatible_build_is_reported_and_new_compatible_identity_reaches_normal_admission() {
    let (_directory, mut manager, verified, bytes, root) =
        setup_package(false, "dlubal-rfem", false);
    manager
        .installer
        .install_package(
            &verified,
            &bytes,
            &super::super::host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &format!("ci_{}", "6".repeat(32)),
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let detector = Arc::new(dlubal_rfem::SoftwareDetector::new([0; 32]));
    let evidence = |version: &str| dlubal_rfem::software::SoftwareEvidence {
        registry_identity: "isolated-test-observation".into(),
        canonical_executable: "C:/isolated-test/RFEM6.exe".into(),
        registry_version: version.into(),
        file_version: version.into(),
        product_version: version.into(),
        architecture: "x86_64".into(),
        executable_digest: sha256(b"isolated-test-software-evidence"),
        trusted_publisher: true,
    };
    *detector.software_evidence.lock().unwrap() = Some(vec![evidence("6.13.0001.1")]);
    Arc::get_mut(&mut manager).unwrap().packages.dlubal_rfem = detector.clone();
    let configuration = manager.get_configuration("dlubal-rfem").unwrap();
    assert!(matches!(
        manager.ensure_provider("dlubal-rfem", &configuration).await,
        Err(PluginError::InvalidContract)
    ));
    let view = manager.get("dlubal-rfem").unwrap();
    assert_eq!(
        view.connection_settings.state,
        super::super::host::types::PluginConnectionStateV1::UnsupportedSoftwareVersion
    );
    assert_eq!(view.error, None);
    assert!(manager.failed_preparations.lock().unwrap().is_empty());
    *detector.software_evidence.lock().unwrap() = Some(vec![evidence("6.14.0013.249")]);
    Arc::get_mut(&mut manager).unwrap().retry_epoch =
        std::time::Instant::now() - std::time::Duration::from_secs(7);
    assert!(
        matches!(
            manager.ensure_provider("dlubal-rfem", &configuration).await,
            Err(PluginError::AgentUnavailable)
        ),
        "compatible software must reach, not bypass, the existing Agent maintenance gate"
    );
    assert!(manager.owned_managed.lock().unwrap().is_empty());
}

#[tokio::test]
async fn preparation_rechecks_crash_after_earlier_live_observation_before_any_handover() {
    use super::super::host::{
        agent_contract_validation::decode_private_control, runtime::shutdown_tests,
    };
    let (_directory, manager, verified, bytes, root) = setup_package(false, "dlubal-rfem", false);
    let connector = format!("ci_{}", "7".repeat(32));
    manager
        .installer
        .install_package(
            &verified,
            &bytes,
            &super::super::host::installer::PackageInstallOperationContext {
                cancelled: &AtomicBool::new(false),
                operation_id: uuid::Uuid::new_v4(),
                connector_id: &connector,
                expected_revision: 1,
                accepted_at: 10,
                trusted_plugin_root: &root,
                report_stage: |_| {},
            },
        )
        .unwrap();
    let desired = manager
        .installer
        .save_configuration(
            "dlubal-rfem",
            2,
            0,
            &serde_json::json!({"type":"object","additionalProperties":false,"properties":{}}),
            serde_json::json!({}),
        )
        .unwrap();
    let (captured, server) =
        super::process_test_fixture::agent_with_maintenance_capture(&manager, "granted", true)
            .await;
    let grant = manager
        .acquire_resource_maintenance("dlubal-rfem", uuid::Uuid::new_v4(), "configure")
        .await
        .unwrap();
    let record = manager.installer.package_records().unwrap().remove(0);
    let software = SoftwareIdentityV1 {
        safe_identity: format!("si_{}", "a".repeat(32)),
        display_name: "Synthetic RFEM software evidence".into(),
        product: "dlubal-rfem".into(),
        exact_build: "6.14.0013.249".into(),
        architecture: "x86_64".into(),
        compatibility: Compatibility::Compatible,
    };
    let mut descriptor = manager.installed_resource(&record).unwrap();
    descriptor["connectorInstanceId"] = serde_json::json!(connector);
    descriptor["generation"] = serde_json::json!(1);
    descriptor["resourceRevision"] = serde_json::json!(1);
    descriptor["url"] = serde_json::json!("http://127.0.0.1:8765/mcp");
    descriptor["bearerToken"] = serde_json::json!("internal-fixture-only-bearer-0123456789abcdef");
    descriptor["softwareIdentity"] = serde_json::json!(software.safe_identity);
    descriptor["ordinaryConfiguration"] = serde_json::json!({});
    descriptor["connectionState"] = serde_json::json!("unverified");
    let descriptor = decode_private_control(&serde_json::to_vec(&descriptor).unwrap()).unwrap();
    let heartbeat = tempfile::tempdir().unwrap();
    let mut process =
        Some(shutdown_tests::owned_native_heartbeat_fixture(1, heartbeat.path()).await);
    manager
        .finalize_prepared_resource(
            &grant,
            (3, &desired),
            (descriptor, &software),
            &mut process,
            None,
        )
        .await
        .unwrap();
    let owned = manager
        .owned_managed
        .lock()
        .unwrap()
        .get(&connector)
        .unwrap()
        .clone();
    // Model the earlier caller's live observation, followed by parent exit while
    // other local metadata work runs. The descendant keeps the status pipe open.
    assert!(owned
        .process
        .lock()
        .await
        .as_mut()
        .unwrap()
        .is_running()
        .unwrap());
    std::fs::write(
        heartbeat.path().join("exit-parent"),
        b"controlled fixture exit",
    )
    .unwrap();
    tokio::time::timeout(std::time::Duration::from_secs(3), async {
        while owned
            .process
            .lock()
            .await
            .as_mut()
            .unwrap()
            .is_running()
            .unwrap()
        {
            tokio::time::sleep(std::time::Duration::from_millis(10)).await;
        }
    })
    .await
    .unwrap();
    let before = captured.lock().unwrap().len();
    let configuration = manager.get_configuration("dlubal-rfem").unwrap();
    let guard = manager.mutation.lock().await;
    let result = manager
        .ensure_provider_under_mutation(
            "dlubal-rfem",
            &configuration,
            None,
            None,
            manager.installer.records().unwrap().revision,
            &guard,
        )
        .await;
    drop(guard);
    let unchanged_generation = manager.installer.package_records().unwrap()[0].generation;
    let same_owner = Arc::ptr_eq(
        manager
            .owned_managed
            .lock()
            .unwrap()
            .get(&connector)
            .unwrap(),
        &owned,
    );
    let after = captured.lock().unwrap().len();
    manager.shutdown().await;
    server.abort();
    assert!(
        matches!(result, Err(PluginError::ProviderExited)),
        "late crash must enter recovery delay before maintenance: {:?}",
        result.err()
    );
    assert_eq!(
        after, before,
        "no new maintenance/grant is allowed before the delay"
    );
    assert_eq!(unchanged_generation, 1);
    assert!(same_owner);
}
