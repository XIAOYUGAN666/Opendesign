//! Signed synthetic bytes for Host transaction tests. Never runnable engineering assets.
use super::transaction_host::{
    catalog::{ArchiveV1, SignedReleaseV1},
    trust::{canonical_bytes, sha256, PublisherTrust, VerifiedRelease},
};
use ed25519_dalek::{Signer, SigningKey};
use std::io::{Cursor, Write};
use zip::{write::SimpleFileOptions, ZipWriter};

/// Retired input for refusal/retention tests; never a trusted installation source.
#[allow(dead_code)]
pub fn untrusted_legacy_rfem_receipt() -> SignedReleaseV1 {
    let receipts: Vec<SignedReleaseV1> =
        serde_json::from_slice(include_bytes!("publisher-retired.receipts.json")).unwrap();
    receipts
        .into_iter()
        .find(|receipt| receipt.release.package_id == "dlubal-rfem")
        .unwrap()
}

pub fn signed_package(
    modified_asset_root: bool,
    native: bool,
    package_id: &str,
    required_secret: bool,
    version: &str,
) -> (
    VerifiedRelease,
    Vec<u8>,
    Vec<u8>,
    PublisherTrust,
    SignedReleaseV1,
) {
    signed_package_with_configuration(
        modified_asset_root,
        native,
        package_id,
        required_secret,
        version,
        None,
    )
}

pub fn signed_package_with_configuration(
    modified_asset_root: bool,
    native: bool,
    package_id: &str,
    required_secret: bool,
    version: &str,
    configuration_override: Option<Vec<u8>>,
) -> (
    VerifiedRelease,
    Vec<u8>,
    Vec<u8>,
    PublisherTrust,
    SignedReleaseV1,
) {
    signed_package_with_configuration_and_slots(
        modified_asset_root,
        native,
        package_id,
        required_secret,
        version,
        configuration_override,
        None,
    )
}

pub fn signed_package_with_configuration_and_slots(
    modified_asset_root: bool,
    native: bool,
    package_id: &str,
    required_secret: bool,
    version: &str,
    configuration_override: Option<Vec<u8>>,
    slots: Option<Vec<super::transaction_host::types::SecretSlotV1>>,
) -> (
    VerifiedRelease,
    Vec<u8>,
    Vec<u8>,
    PublisherTrust,
    SignedReleaseV1,
) {
    let source = std::env::var_os("MANAGED_PLUGIN_FIXTURE_SOURCE")
        .map(std::path::PathBuf::from)
        .unwrap_or_else(|| {
            std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
                .ancestors()
                .nth(4)
                .unwrap()
                .join("opendesign-plugins/tests/fixtures/fixture-engineering")
        });
    let mut identity: serde_json::Value =
        serde_json::from_slice(&std::fs::read(source.join("plugin.json")).unwrap()).unwrap();
    identity["name"] = serde_json::json!(package_id);
    identity["version"] = serde_json::json!(version);
    let extension = &mut identity["extensions"]["io.github.xiaoyugan666.native"];
    extension["components"][0]["id"] = serde_json::json!(package_id);
    if required_secret {
        extension["secretSlots"] =
            serde_json::json!([{ "fieldId":"dlubal-api-key", "componentId":package_id }]);
    }
    if let Some(slots) = slots {
        extension["secretSlots"] = serde_json::to_value(slots).unwrap();
    }
    // A synthetic RFEM policy fixture must still declare the real software
    // admission requirement. Bytes/processes remain test doubles, never SDK evidence.
    if package_id == "dlubal-rfem" && !native {
        extension["software"] = serde_json::json!({"product":"dlubal-rfem","major":6,
            "supportedBuilds":["6.14.0013.249"]});
    }
    if native {
        extension["routine"]["kind"] = serde_json::json!("rhino-yak-bridge");
        extension["software"] =
            serde_json::json!({"product":"rhino","major":8,"supportedBuilds":["8.26.25349.19001"]});
        extension["components"] = serde_json::json!([{ "kind":"connector", "id":package_id },{ "kind":"native", "id":"fixture-bridge" }]);
        extension["native"] = serde_json::json!({"packageId":"fixture-bridge","version":"0.1.0","relativePath":"native/fixture-bridge.yak","sha256":sha256(b"synthetic-yak"),"contractVersion":1,"contractDigest":sha256(b"{}"),"pluginId":"a74fd237-43c7-4090-bbe7-6cc5cb6a9c4a"});
    }
    let root = serde_json::to_vec(&identity).unwrap();
    let mut release = serde_json::json!({"manifestSchemaVersion":1,"connectorBuildId":format!("sha256:{}","a".repeat(64))});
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
    release["pluginVersion"] = serde_json::json!(version);
    release["releaseSequence"] = serde_json::json!(if version == "0.1.0" { 1 } else { 2 });
    release["artifactVariantId"] = serde_json::json!("windows-x86_64-fixture-engineering-1");
    if native {
        release["native"] =
            identity["extensions"]["io.github.xiaoyugan666.native"]["native"].clone();
    }
    let mut asset_root = root.clone();
    if modified_asset_root {
        asset_root.push(b'\n');
    }
    let preview = br#"{"normalizationVersion":1,"tools":[]}"#.to_vec();
    let configuration = configuration_override.unwrap_or_else(|| if required_secret {
        br#"{"type":"object","additionalProperties":false,"required":["dlubal-api-key"],"properties":{"dlubal-api-key":{"type":"string","format":"password","writeOnly":true}}}"#.to_vec()
    } else {
        br#"{"type":"object","additionalProperties":false,"properties":{}}"#.to_vec()
    });
    let mut files = vec![
        ("plugin.json", asset_root),
        (
            "runtime/python/python.exe",
            b"test-only-executable".to_vec(),
        ),
        ("configuration.schema.json", configuration),
        ("tool-preview.json", preview.clone()),
        ("NOTICES.txt", b"fixture".to_vec()),
        ("README.md", b"Synthetic transaction fixture".to_vec()),
        (
            "skills/fixture/SKILL.md",
            b"---\nname: fixture\ndescription: Synthetic fixture skill\n---\nSynthetic fixture skill; engineering runtime not available".to_vec(),
        ),
    ];
    if package_id == "dlubal-rfem" && !native {
        // Policy tests reuse a controlled native process; these declarations
        // allow the real preparation/readback path, not an SDK bootstrap claim.
        files.extend([
            (
                "startup-envelope.schema.json",
                br#"{"type":"object"}"#.to_vec(),
            ),
            (
                "execution-status.schema.json",
                br#"{"type":"object"}"#.to_vec(),
            ),
        ]);
    }
    if native {
        files.extend([
            ("native/fixture-bridge.yak", b"synthetic-yak".to_vec()),
            ("contracts/protocol.json", b"{}".to_vec()),
            ("contracts/connector-build.json", b"{}".to_vec()),
            ("contracts/tool-catalog.json", preview.clone()),
        ]);
        release["connectorBuildId"] = serde_json::json!(sha256(b"{}"));
    }
    files.push(("sbom.spdx.json", b"{}".to_vec()));
    let inventory = canonical_bytes(&serde_json::json!({"schemaVersion":1,"files":files.iter().map(|(path,bytes)|serde_json::json!({"path":path,"byteLength":bytes.len(),"sha256":sha256(bytes)})).collect::<Vec<_>>()})).unwrap();
    release["filesDigest"] = serde_json::json!(sha256(&inventory));
    release["sbomDigest"] = serde_json::json!(sha256(b"{}"));
    release["toolCatalogDigest"] = serde_json::json!(sha256(&preview));
    let release = serde_json::from_value(release).unwrap();
    files.push(("files.json", inventory));
    files.push(("release.json", canonical_bytes(&release).unwrap()));
    let mut archive = ZipWriter::new(Cursor::new(Vec::new()));
    for (path, bytes) in files {
        archive
            .start_file(path, SimpleFileOptions::default())
            .unwrap();
        archive.write_all(&bytes).unwrap();
    }
    let bytes = archive.finish().unwrap().into_inner();
    let key = SigningKey::from_bytes(&[9; 32]);
    let trust = PublisherTrust::new([("fixture".into(), key.verifying_key().to_bytes())]);
    let mut receipt=SignedReleaseV1 {release,archive:ArchiveV1 {url:format!("https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/plugin-{package_id}-v{version}/{package_id}.zip"),byte_length:bytes.len() as u64,sha256:sha256(&bytes)},publisher_key_id:"fixture".into(),not_before:1,expires_at:9999,revoked:false,signature:String::new()};
    receipt.signature = key
        .sign(&receipt.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect();
    (
        trust.verify(&receipt, 10, None).unwrap(),
        bytes,
        root,
        trust,
        receipt,
    )
}
