use serde_json::{json, Value};

pub const PLUGIN_ID: &str = "74a1e8f4-1134-4686-a3e5-ee8bf393dec9";

pub fn release() -> Value {
    json!({
        "manifestSchemaVersion": 1,
        "packageId": "rhino",
        "pluginVersion": "0.1.0",
        "releaseSequence": 1,
        "artifactVariantId": "windows-x86_64-rhino-8",
        "platform": {"os": "windows", "architecture": "x86_64"},
        "hostContract": {"min": 1, "max": 1},
        "agentContract": {"min": 1, "max": 1},
        "startupEnvelopeVersion": 3,
        "entrypoint": "runtime/python/python.exe",
        "module": "rhino_mcp.managed_bootstrap",
        "components": [
            {"kind": "connector", "id": "rhino"},
            {"kind": "native", "id": "rhino-mcp-bridge"}
        ],
        "mcp": {"transport": "streamable-http", "path": "/mcp"},
        "software": {"product": "rhino", "major": 8, "supportedBuilds": ["8.17.25066.7001"]},
        "adapter": {"distribution": "rhino-common", "version": "8.17.0"},
        "connectorBuildId": format!("sha256:{}", "1".repeat(64)),
        "toolCatalogDigest": format!("sha256:{}", "2".repeat(64)),
        "configurationSchemaVersion": 1,
        "filesDigest": format!("sha256:{}", "3".repeat(64)),
        "sbomDigest": format!("sha256:{}", "4".repeat(64)),
        "native": {
            "packageId": "rhino-mcp-bridge",
            "version": "0.1.0",
            "relativePath": "native/rhino-mcp-bridge-0.1.0-rh8-win.yak",
            "sha256": format!("sha256:{}", "5".repeat(64)),
            "contractVersion": 1,
            "contractDigest": format!("sha256:{}", "6".repeat(64)),
            "capabilityDigest": format!("sha256:{}", "7".repeat(64)),
            "pluginId": PLUGIN_ID
        }
    })
}
