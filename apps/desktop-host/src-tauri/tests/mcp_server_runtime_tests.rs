use std::{
    collections::BTreeMap,
    ffi::OsString,
    fs,
    path::{Path, PathBuf},
    sync::Arc,
    time::Duration,
};

use anyhow::Result;
use opendesign_desktop_host::{
    commands::providers::{
        install_provider_with_registry, refresh_provider_health_with_registry,
        start_provider_with_registry, stop_provider_with_registry,
    },
    services::{
        capability_registry_store::CapabilityRegistryStore,
        mcp_server_runtime::{
            ProviderHealthSpec, ProviderInstallResult, ProviderLaunchSpec, ProviderProcessSpec,
            ProviderRuntimeAdapter,
        },
        mcp_server_runtime_registry::ProviderRuntimeRegistry,
        tool_runtime_state_store::ToolRuntimeStateStore,
    },
};

#[test]
fn running_mcp_server_exports_only_official_mcp_config() {
    let config = opendesign_desktop_host::services::mcp_server_runtime::official_mcp_config(
        "127.0.0.1",
        8765,
        "/mcp",
    );

    assert_eq!(config["transport"], "http");
    assert_eq!(config["url"], "http://127.0.0.1:8765/mcp");
    assert!(config.get("command").is_none());
    assert!(config.get("cwd").is_none());
    assert!(config.get("env").is_none());
    assert!(config.get("port").is_none());
}

#[derive(Debug)]
struct FakeProviderAdapter {
    provider_id: String,
    manifest_path: PathBuf,
}

impl ProviderRuntimeAdapter for FakeProviderAdapter {
    fn provider_id(&self) -> &str {
        &self.provider_id
    }

    fn manifest_path(&self) -> PathBuf {
        self.manifest_path.clone()
    }

    fn install(&self) -> Result<ProviderInstallResult> {
        Ok(ProviderInstallResult {
            manifest_path: self.manifest_path.clone(),
            preflight: None,
        })
    }

    fn launch_spec(&self) -> Result<ProviderLaunchSpec> {
        Ok(ProviderLaunchSpec {
            preflight: None,
            process: ProviderProcessSpec {
                program: self
                    .manifest_path
                    .parent()
                    .expect("provider dir")
                    .join("missing-provider-executable"),
                args: vec![self.provider_id.clone()],
                cwd: self
                    .manifest_path
                    .parent()
                    .expect("provider dir")
                    .to_path_buf(),
                env: BTreeMap::<String, OsString>::new(),
            },
            endpoint: format!("http://127.0.0.1/{}/mcp", self.provider_id),
        })
    }

    fn health_spec(&self) -> Result<ProviderHealthSpec> {
        Ok(ProviderHealthSpec {
            endpoint: format!("http://127.0.0.1/{}/mcp", self.provider_id),
            expected_tool_count: 1,
            readiness_error: format!("{} is not ready", self.provider_id),
        })
    }
}

#[tokio::test]
async fn generic_install_supports_two_registered_provider_adapters() {
    let temp = tempfile::tempdir().expect("temp");
    let capability_store = CapabilityRegistryStore::new(temp.path().join("capabilities.json"));
    let runtime_store = ToolRuntimeStateStore::new(temp.path().join("runtime.json"));
    let mut registry = ProviderRuntimeRegistry::new();

    for provider_id in ["provider-a", "provider-b"] {
        let manifest_path = write_manifest(temp.path(), provider_id);
        registry
            .register(Arc::new(FakeProviderAdapter {
                provider_id: provider_id.to_string(),
                manifest_path,
            }))
            .expect("register provider");
        install_provider_with_registry(
            provider_id,
            &registry,
            &capability_store,
            &runtime_store,
            false,
        )
        .await
        .expect("install provider");
    }

    let snapshot = runtime_store.read_or_default().expect("runtime snapshot");
    let provider_ids = snapshot
        .providers
        .iter()
        .map(|provider| provider.provider_id.as_str())
        .collect::<Vec<_>>();
    assert!(provider_ids.contains(&"provider-a"));
    assert!(provider_ids.contains(&"provider-b"));

    let provider_b = registry.get("provider-b").expect("provider-b adapter");
    assert_eq!(
        provider_b.launch_spec().expect("launch spec").process.args,
        ["provider-b"]
    );
    assert_eq!(
        provider_b
            .health_spec()
            .expect("health spec")
            .expected_tool_count,
        1
    );

    let capabilities = capability_store
        .read_existing()
        .expect("capability registry snapshot");
    assert!(capabilities
        .capabilities
        .iter()
        .any(|capability| capability.provider_id == "provider-b"
            && capability.capability_id == "provider-b_software"));
}

#[tokio::test]
async fn generic_start_stop_and_health_dispatch_without_provider_id_branches() {
    let temp = tempfile::tempdir().expect("temp");
    let capability_store = CapabilityRegistryStore::new(temp.path().join("capabilities.json"));
    let runtime_store = ToolRuntimeStateStore::new(temp.path().join("runtime.json"));
    let manifest_path = write_manifest(temp.path(), "provider-b");
    let mut registry = ProviderRuntimeRegistry::new();
    registry
        .register(Arc::new(FakeProviderAdapter {
            provider_id: "provider-b".to_string(),
            manifest_path,
        }))
        .expect("register provider");
    install_provider_with_registry(
        "provider-b",
        &registry,
        &capability_store,
        &runtime_store,
        false,
    )
        .await
        .expect("install provider");

    let start_snapshot = start_provider_with_registry(
        "provider-b",
        &registry,
        &runtime_store,
        Duration::from_millis(10),
    )
    .await
    .expect("start error snapshot");
    let start_provider = start_snapshot
        .providers
        .iter()
        .find(|provider| provider.provider_id == "provider-b")
        .expect("provider-b");
    assert_eq!(start_provider.status, "error");
    assert!(start_provider.message.is_some());

    let stop_snapshot = stop_provider_with_registry("provider-b", &registry, &runtime_store)
        .await
        .expect("stop provider");
    assert_eq!(
        stop_snapshot
            .providers
            .iter()
            .find(|provider| provider.provider_id == "provider-b")
            .expect("provider-b")
            .status,
        "stopped"
    );

    let health_snapshot = refresh_provider_health_with_registry(
        "provider-b",
        &registry,
        &runtime_store,
        Duration::from_millis(10),
    )
    .await
    .expect("refresh provider health");
    assert_eq!(
        health_snapshot
            .providers
            .iter()
            .find(|provider| provider.provider_id == "provider-b")
            .expect("provider-b")
            .status,
        "stopped"
    );
}

#[test]
fn registry_rejects_duplicate_provider_adapter_registration() {
    let temp = tempfile::tempdir().expect("temp");
    let manifest_path = write_manifest(temp.path(), "provider-a");
    let mut registry = ProviderRuntimeRegistry::new();

    registry
        .register(Arc::new(FakeProviderAdapter {
            provider_id: "provider-a".to_string(),
            manifest_path: manifest_path.clone(),
        }))
        .expect("first registration");
    let error = registry
        .register(Arc::new(FakeProviderAdapter {
            provider_id: "provider-a".to_string(),
            manifest_path,
        }))
        .expect_err("duplicate registration must fail")
        .to_string();

    assert!(error.contains("provider-a"));
    assert!(error.contains("already registered"));
}

fn write_manifest(root: &Path, provider_id: &str) -> PathBuf {
    let provider_dir = root.join(provider_id);
    fs::create_dir_all(&provider_dir).expect("provider dir");
    let manifest_path = provider_dir.join("manifest.json");
    fs::write(
        &manifest_path,
        serde_json::to_string_pretty(&serde_json::json!({
            "id": provider_id,
            "name": provider_id,
            "version": "0.1.0",
            "description": "Fake provider.",
            "kind": "mcp",
            "execution": "mcp",
            "sessionMode": "stateful",
            "discoveryMode": "manifest",
            "transport": {
                "type": "streamable-http",
                "endpointMode": "managed-local",
                "host": "127.0.0.1",
                "portEnv": "FAKE_PROVIDER_PORT",
                "path": "/mcp"
            },
            "command": {
                "program": "fake-provider",
                "args": [],
                "cwd": ".",
                "envFileEnv": "FAKE_ENV_FILE"
            },
            "capabilities": [
                {
                    "capabilityId": format!("{provider_id}_software"),
                    "domain": "engineering_software",
                    "resourceType": "desktop_software",
                    "actions": ["read"],
                    "risks": ["read"],
                    "profiles": {
                        "software": provider_id
                    }
                }
            ],
            "tools": [
                {
                    "name": format!("{provider_id}_read"),
                    "capabilityId": format!("{provider_id}_software"),
                    "action": "read",
                    "displayName": "Read",
                    "category": "read",
                    "risk": "read",
                    "enabledByDefault": true,
                    "description": "Read provider state.",
                    "interrupt": {
                        "required": false
                    }
                }
            ]
        }))
        .expect("manifest json"),
    )
    .expect("write manifest");
    manifest_path
}
