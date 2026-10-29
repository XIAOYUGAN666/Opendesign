use desktop_core::plugins::host::{catalog::SignedReleaseV1, trust::PublisherTrust};
use serde::Deserialize;
use std::{fs, path::Path};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct FrozenRfemManifest {
    canonical_signing_bytes_base64: String,
    signature: String,
    verification_timestamp: u64,
    verification_outcome: String,
}

#[test]
fn rfem_signed_manifest_bytes_and_signature_outcome_remain_exact() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"));
    let release: SignedReleaseV1 = serde_json::from_slice(
        &fs::read(root.join("tests/fixtures/plugins/publisher-current.rfem.json")).unwrap(),
    )
    .unwrap();
    let frozen: FrozenRfemManifest = serde_json::from_slice(
        &fs::read(root.join("tests/fixtures/plugins/rfem_manifest_canonical.json")).unwrap(),
    )
    .unwrap();
    let expected_bytes = decode_base64(&frozen.canonical_signing_bytes_base64);

    assert_eq!(release.signing_bytes().unwrap(), expected_bytes);
    assert_eq!(release.signature, frozen.signature);
    assert_eq!(frozen.verification_outcome, "verified");
    assert!(PublisherTrust::production()
        .verify(&release, frozen.verification_timestamp, None)
        .is_ok());
}

#[test]
fn host_is_package_neutral_and_software_adapters_do_not_register_plugins() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"));
    let plugins = root.join("src/plugins");
    let host = plugins.join("host");
    let rfem = plugins.join("dlubal_rfem");

    assert!(host.is_dir(), "shared plugin Host module is missing");
    assert!(rfem.is_dir(), "RFEM package owner module is missing");

    let mut host_sources = Vec::new();
    collect_rust_sources(&host, &mut host_sources);
    assert!(
        !host_sources.is_empty(),
        "shared plugin Host has no Rust sources"
    );
    for path in host_sources {
        let source = fs::read_to_string(&path).unwrap();
        // Package-specific fixtures in inline unit tests are not production Host coupling.
        let source = match source.split_once("#[cfg(test)]") {
            Some((production, tests)) if tests.trim_start().starts_with("mod tests") => production,
            _ => source.as_str(),
        };
        let lowered = source.to_ascii_lowercase();
        for forbidden in [
            "dlubal_rfem::",
            "software_detection",
            "software_windows",
            "dlubal-rfem",
            "6.14.0013.249",
            "dlubal_rfem_mcp",
            "api_key_value",
            "apiKeyValue",
        ] {
            assert!(
                !lowered.contains(&forbidden.to_ascii_lowercase()),
                "{} contains package-specific token {forbidden}",
                path.display()
            );
        }
    }

    let generic_secrets = fs::read_to_string(host.join("secrets.rs")).unwrap();
    assert!(generic_secrets.contains("pub struct CredentialValue"));
    assert!(generic_secrets.contains("pub trait PluginSecretStore"));
    assert!(
        !rfem.join("secrets.rs").exists(),
        "credentials have one generic owner"
    );
    assert!(host.join("credential_store.rs").is_file());
    let manager = fs::read_to_string(plugins.join("manager.rs")).unwrap();
    assert!(!manager.contains("enum PackageRef"));
    assert!(!manager.contains("struct PackageRegistry"));
    assert!(!manager.contains("native_secret_store"));
}

fn collect_rust_sources(directory: &Path, output: &mut Vec<std::path::PathBuf>) {
    for entry in fs::read_dir(directory).unwrap() {
        let path = entry.unwrap().path();
        if path.is_dir() {
            collect_rust_sources(&path, output);
        } else if path.extension().is_some_and(|extension| extension == "rs") {
            output.push(path);
        }
    }
}

fn decode_base64(input: &str) -> Vec<u8> {
    const ALPHABET: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut output = Vec::new();
    let mut accumulator = 0_u32;
    let mut bit_count = 0_u32;
    for byte in input.bytes().take_while(|byte| *byte != b'=') {
        let value = ALPHABET
            .iter()
            .position(|candidate| *candidate == byte)
            .unwrap() as u32;
        accumulator = (accumulator << 6) | value;
        bit_count += 6;
        if bit_count >= 8 {
            bit_count -= 8;
            output.push((accumulator >> bit_count) as u8);
            accumulator &= (1 << bit_count) - 1;
        }
    }
    output
}

#[test]
fn third_internal_package_uses_closed_routine_kind_and_version() {
    use desktop_core::plugins::host::{
        routines::{resolve_routine, NativeRoutineAdapter},
        types::{NativeRoutineKindV1, NativeRoutineV1, PluginError},
    };
    // A routine contains no package ID: a third trusted internal package takes the same path.
    assert_eq!(
        resolve_routine(&NativeRoutineV1 {
            kind: NativeRoutineKindV1::ManagedConnector,
            version: 1
        })
        .unwrap(),
        NativeRoutineAdapter::ManagedConnector
    );
    assert_eq!(
        resolve_routine(&NativeRoutineV1 {
            kind: NativeRoutineKindV1::ManagedConnector,
            version: 2
        })
        .unwrap_err(),
        PluginError::UnsupportedOperation
    );
}
