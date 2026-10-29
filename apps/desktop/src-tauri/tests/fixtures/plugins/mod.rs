#[allow(dead_code)]
pub mod unified;
use serde_json::{json, Value};

pub fn release() -> Value {
    json!({
        "manifestSchemaVersion": 1, "packageId": "dlubal-rfem", "pluginVersion": "0.1.0",
        "releaseSequence": 1,
        "artifactVariantId": "windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13",
        "platform": {"os": "windows", "architecture": "x86_64"},
        "hostContract": {"min": 1, "max": 1}, "agentContract": {"min": 1, "max": 1},
        "startupEnvelopeVersion": 1, "entrypoint": "runtime/python/python.exe",
        "module": "dlubal_rfem_mcp.managed_bootstrap",
        "components": [{"kind": "provider", "id": "dlubal-rfem"}],
        "mcp": {"transport": "streamable-http", "path": "/mcp"},
        "software": {"product": "dlubal-rfem", "major": 6, "supportedBuilds": ["6.14.0013.249"]},
        "adapter": {"distribution": "dlubal.api", "version": "2.14.13"},
        "connectorBuildId": format!("sha256:{}", "a".repeat(64)),
        "toolCatalogDigest": format!("sha256:{}", "b".repeat(64)),
        "configurationSchemaVersion": 1,
        "filesDigest": format!("sha256:{}", "c".repeat(64)),
        "sbomDigest": format!("sha256:{}", "d".repeat(64))
    })
}

#[allow(dead_code)]
pub fn signed_archive() -> (desktop_core::plugins::host::trust::VerifiedRelease, Vec<u8>) {
    signed_archive_with_preview(None)
}

pub fn signed_archive_with_preview(
    preview_override: Option<Vec<u8>>,
) -> (desktop_core::plugins::host::trust::VerifiedRelease, Vec<u8>) {
    use desktop_core::plugins::host::{
        catalog::{ArchiveV1, SignedReleaseV1},
        trust::{canonical_bytes, sha256, PublisherTrust},
        types::ReleaseManifestV1,
    };
    use ed25519_dalek::{Signer, SigningKey};
    use std::io::{Cursor, Write};
    use zip::{write::SimpleFileOptions, ZipWriter};
    let canonical_preview = canonical_bytes(&json!({"normalizationVersion":1,"tools":[]})).unwrap();
    let preview = preview_override.unwrap_or_else(|| canonical_preview.clone());
    let configuration = canonical_bytes(&json!({"type":"object", "additionalProperties":false,
        "properties":{"dlubal-api-key":{"type":"string", "writeOnly":true}}}))
    .unwrap();
    let mut files = vec![
        (
            "runtime/python/python.exe",
            b"test-only-executable".to_vec(),
        ),
        ("configuration.schema.json", configuration),
        ("tool-preview.json", preview.clone()),
        ("sbom.spdx.json", b"{}".to_vec()),
        ("NOTICES.txt", b"test fixture".to_vec()),
    ];
    let inventory = canonical_bytes(
        &json!({"schemaVersion":1,"files":files.iter().map(|(path, bytes)|
        json!({"path":path,"byteLength":bytes.len(),"sha256":sha256(bytes)})).collect::<Vec<_>>()}),
    )
    .unwrap();
    let mut value = release();
    value["filesDigest"] = json!(sha256(&inventory));
    value["sbomDigest"] = json!(sha256(b"{}"));
    value["toolCatalogDigest"] = json!(sha256(&canonical_preview));
    let manifest = ReleaseManifestV1::decode(&canonical_bytes(&value).unwrap()).unwrap();
    files.push(("files.json", inventory));
    files.push(("release.json", canonical_bytes(&manifest).unwrap()));
    let mut archive = ZipWriter::new(Cursor::new(Vec::new()));
    for (path, bytes) in files {
        archive
            .start_file(path, SimpleFileOptions::default())
            .unwrap();
        archive.write_all(&bytes).unwrap();
    }
    let archive = archive.finish().unwrap().into_inner();
    let key = SigningKey::from_bytes(&[9; 32]);
    let trust = PublisherTrust::new([("fixture".into(), key.verifying_key().to_bytes())]);
    let mut signed = SignedReleaseV1 { release: manifest, archive: ArchiveV1 {
        url: "https://github.com/XIAOYUGAN666/opendesign-plugin-releases/releases/download/plugin-dlubal-rfem-v0.1.0/dlubal-rfem-0.1.0-windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13.zip".into(),
        byte_length: archive.len() as u64, sha256: sha256(&archive),
    }, publisher_key_id: "fixture".into(), not_before: 1, expires_at: 9999, revoked: false, signature: String::new() };
    signed.signature = key
        .sign(&signed.signing_bytes().unwrap())
        .to_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    (trust.verify(&signed, 10, None).unwrap(), archive)
}
