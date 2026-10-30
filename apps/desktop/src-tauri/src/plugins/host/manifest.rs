//! Offline validation of portable manifests and Connector-owned configuration.
use super::types::{
    valid_domain_id, valid_relative_file_path, NativeExtensionV1, NativeRoutineKindV1, PluginError,
    ReleaseManifestV1, SecretSlotV1,
};
use jsonschema::{Retrieve, Uri, Validator};
use serde_json::Value;
use std::{collections::BTreeSet, sync::OnceLock};

pub const STANDARD_SCHEMA_SHA256: &str =
    "sha256:0a4aad95ce337878ad38802ebf0daa3fde76abe3f65400c86bcbb1ec0b3ab883";
pub const NATIVE_EXTENSION_NAMESPACE: &str = "io.github.xiaoyugan666.native";
const STANDARD_SCHEMA: &[u8] =
    include_bytes!("../../../resources/plugins/schemas/agent-plugins-1.0.0.schema.json");
const MAX_MANIFEST_BYTES: usize = 65536;
const MAX_CONFIGURATION_BYTES: usize = 65536;

/// Export the portable root directly from its pinned official authority, rather
/// than reproducing Agent Plugins fields in a second handwritten model.
pub struct StandardPluginManifest;

impl schemars::JsonSchema for StandardPluginManifest {
    fn schema_name() -> std::borrow::Cow<'static, str> {
        "AgentPluginsManifestV1".into()
    }
    fn json_schema(_: &mut schemars::SchemaGenerator) -> schemars::Schema {
        let value: Value =
            serde_json::from_slice(STANDARD_SCHEMA).expect("bundled standard schema JSON");
        value.try_into().expect("bundled standard object schema")
    }
}

struct OfflineOnly;

impl Retrieve for OfflineOnly {
    fn retrieve(&self, _: &Uri<String>) -> Result<Value, Box<dyn std::error::Error + Send + Sync>> {
        Err("externalSchemaRejected".into())
    }
}

/// Reject external references before compilation; the retriever also denies I/O.
/// IDs and annotations never grant access to files or network resources.
fn check_offline_schema(value: &Value, depth: usize) -> Result<(), PluginError> {
    if depth > 64 {
        return Err(PluginError::InvalidContract);
    }
    if let Value::Object(object) = value {
        for (key, child) in object {
            if matches!(key.as_str(), "$ref" | "$dynamicRef" | "$recursiveRef")
                && !child.as_str().is_some_and(|r| r.starts_with('#'))
            {
                return Err(PluginError::InvalidContract);
            }
            if key == "$schema"
                && !child.as_str().is_some_and(|s| {
                    matches!(
                        s,
                        "https://json-schema.org/draft/2020-12/schema"
                            | "https://json-schema.org/draft/2019-09/schema"
                            | "http://json-schema.org/draft-07/schema#"
                            | "http://json-schema.org/draft-06/schema#"
                            | "http://json-schema.org/draft-04/schema#"
                    )
                })
            {
                return Err(PluginError::InvalidContract);
            }
            match key.as_str() {
                "properties" | "patternProperties" | "$defs" | "definitions"
                | "dependentSchemas" => {
                    if let Some(map) = child.as_object() {
                        for schema in map.values() {
                            check_offline_schema(schema, depth + 1)?;
                        }
                    }
                }
                "allOf" | "anyOf" | "oneOf" | "prefixItems" => {
                    if let Some(array) = child.as_array() {
                        for schema in array {
                            check_offline_schema(schema, depth + 1)?;
                        }
                    }
                }
                "items" => {
                    if let Some(array) = child.as_array() {
                        for schema in array {
                            check_offline_schema(schema, depth + 1)?;
                        }
                    } else {
                        check_offline_schema(child, depth + 1)?;
                    }
                }
                "dependencies" => {
                    if let Some(map) = child.as_object() {
                        for schema in map.values().filter(|v| !v.is_array()) {
                            check_offline_schema(schema, depth + 1)?;
                        }
                    }
                }
                "additionalProperties"
                | "unevaluatedProperties"
                | "propertyNames"
                | "contains"
                | "additionalItems"
                | "unevaluatedItems"
                | "not"
                | "if"
                | "then"
                | "else"
                | "contentSchema" => {
                    check_offline_schema(child, depth + 1)?;
                }
                _ => {}
            }
        }
    }
    Ok(())
}

fn compile_schema(schema: &Value) -> Result<Validator, PluginError> {
    if serde_json::to_vec(schema)
        .map_err(|_| PluginError::InvalidContract)?
        .len()
        > MAX_CONFIGURATION_BYTES
    {
        return Err(PluginError::InvalidContract);
    }
    check_offline_schema(schema, 0)?;
    jsonschema::options()
        .with_retriever(OfflineOnly)
        .build(schema)
        .map_err(|_| PluginError::InvalidContract)
}

fn standard_validator() -> Result<&'static Validator, PluginError> {
    static VALIDATOR: OnceLock<Result<Validator, PluginError>> = OnceLock::new();
    VALIDATOR
        .get_or_init(|| {
            if super::trust::sha256(STANDARD_SCHEMA) != STANDARD_SCHEMA_SHA256 {
                return Err(PluginError::InvalidContract);
            }
            let schema: Value = serde_json::from_slice(STANDARD_SCHEMA)
                .map_err(|_| PluginError::InvalidContract)?;
            compile_schema(&schema)
        })
        .as_ref()
        .map_err(|error| *error)
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PluginManifestIdentity {
    pub package_id: String,
    pub plugin_version: Option<String>,
}

#[derive(Clone, Debug)]
pub struct VerifiedPluginManifest {
    pub identity: PluginManifestIdentity,
    pub manifest: Value,
    pub native: Option<NativeExtensionV1>,
    pub ignored_root_fields: Vec<String>,
    pub ignored_extension_namespaces: Vec<String>,
    pub ignored_extensions: bool,
    original_bytes: Vec<u8>,
}

impl VerifiedPluginManifest {
    pub fn original_bytes(&self) -> &[u8] {
        &self.original_bytes
    }

    pub fn verify_skill_receipt(
        &self,
        release: &super::catalog::SkillReleaseV1,
    ) -> Result<(), PluginError> {
        if !standard_validator()?.is_valid(&self.manifest)
            || self.native.is_some()
            || self.identity.package_id != release.package_id
            || self.identity.plugin_version.as_deref() != Some(&release.plugin_version.to_string())
        {
            return Err(PluginError::InvalidContract);
        }
        Ok(())
    }

    /// Team Stable receipts additionally require the strict official root
    /// schema. This is separate from portable loading's normative ignore rules.
    pub fn verify_receipt(&self, release: &ReleaseManifestV1) -> Result<(), PluginError> {
        if !standard_validator()?.is_valid(&self.manifest) {
            return Err(PluginError::InvalidContract);
        }
        let native = self.native.as_ref().ok_or(PluginError::InvalidContract)?;
        if self.identity.package_id != release.package_id
            || self.identity.plugin_version.as_deref() != Some(&release.plugin_version.to_string())
            || native.platform != release.platform
            || native.host_contract != release.host_contract
            || native.agent_contract != release.agent_contract
            || native.startup_envelope_version != release.startup_envelope_version
            || native.entrypoint != release.entrypoint
            || native.module != release.module
            || native.components != release.components
            || native.mcp != release.mcp
            || native.software != release.software
            || native.adapter != release.adapter
            || native.configuration_schema_version != release.configuration_schema_version
            || native.native != release.native
        {
            return Err(PluginError::ArtifactMismatch);
        }
        validate_native(
            native,
            &release.package_id,
            &release.plugin_version.to_string(),
        )?;
        // The V1 release schema validates common fields. The V3 connector
        // startup contract is bound above and by validate_native.
        let mut common = release.clone();
        common.startup_envelope_version = 1;
        common.validate()
    }
}

#[derive(Clone, Debug)]
pub struct ConfigurationRules {
    pub configuration_schema: Value,
    pub ordinary_schema: Value,
    pub required_secret_fields: Vec<String>,
}

pub fn parse_plugin_manifest(bytes: &[u8]) -> Result<VerifiedPluginManifest, PluginError> {
    if bytes.len() > MAX_MANIFEST_BYTES {
        return Err(PluginError::InvalidContract);
    }
    let manifest: Value =
        serde_json::from_slice(bytes).map_err(|_| PluginError::InvalidContract)?;
    let root = manifest.as_object().ok_or(PluginError::InvalidContract)?;
    let mut projection = serde_json::Map::new();
    let mut ignored_root_fields = Vec::new();
    let mut ignored_extension_namespaces = Vec::new();
    let mut ignored_extensions = false;
    for (key, value) in root {
        if matches!(
            key.as_str(),
            "$schema"
                | "name"
                | "version"
                | "description"
                | "author"
                | "homepage"
                | "repository"
                | "license"
                | "keywords"
        ) {
            projection.insert(key.clone(), value.clone());
        } else if key == "extensions" {
            if let Some(extensions) = value.as_object() {
                let mut implemented = serde_json::Map::new();
                for (namespace, data) in extensions {
                    if namespace == NATIVE_EXTENSION_NAMESPACE || namespace == "com.openai" {
                        implemented.insert(namespace.clone(), data.clone());
                    } else {
                        ignored_extension_namespaces.push(diagnostic_key(namespace));
                    }
                }
                projection.insert(key.clone(), Value::Object(implemented));
            } else {
                ignored_extensions = true;
            }
        } else {
            ignored_root_fields.push(diagnostic_key(key));
        }
    }
    if !standard_validator()?.is_valid(&Value::Object(projection)) {
        return Err(PluginError::InvalidContract);
    }
    let package_id = manifest["name"]
        .as_str()
        .ok_or(PluginError::InvalidContract)?
        .to_owned();
    let plugin_version = manifest
        .get("version")
        .and_then(Value::as_str)
        .map(str::to_owned);
    let native = manifest
        .get("extensions")
        .and_then(|e| e.get(NATIVE_EXTENSION_NAMESPACE))
        .map(|value| {
            if value
                .get("routine")
                .and_then(|routine| routine.get("kind"))
                .and_then(Value::as_str)
                .is_some_and(|kind| {
                    !matches!(
                        kind,
                        "managed-connector" | "managed-provider" | "rhino-yak-bridge"
                    )
                })
            {
                return Err(PluginError::UnsupportedOperation);
            }
            serde_json::from_value::<NativeExtensionV1>(value.clone())
                .map_err(|_| PluginError::InvalidContract)
        })
        .transpose()?;
    if let Some(native) = &native {
        validate_native(
            native,
            &package_id,
            plugin_version
                .as_deref()
                .ok_or(PluginError::InvalidContract)?,
        )?;
    }
    Ok(VerifiedPluginManifest {
        identity: PluginManifestIdentity {
            package_id,
            plugin_version,
        },
        manifest,
        native,
        ignored_root_fields,
        ignored_extension_namespaces,
        ignored_extensions,
        original_bytes: bytes.to_vec(),
    })
}

fn diagnostic_key(key: &str) -> String {
    if key.len() <= 128
        && key
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-' | b'.' | b'$'))
    {
        key.into()
    } else {
        "unknownField".into()
    }
}

pub fn validate_configuration(schema: &Value, values: &Value) -> Result<Value, PluginError> {
    if serde_json::to_vec(values)
        .map_err(|_| PluginError::InvalidContract)?
        .len()
        > MAX_CONFIGURATION_BYTES
        || !compile_schema(schema)?.is_valid(values)
    {
        return Err(PluginError::InvalidContract);
    }
    Ok(values.clone())
}

/// Scalar secret validation never serializes, clones, or returns the input.
pub(crate) fn validate_secret_scalar(
    schema: &Value,
    secret: &super::secrets::CredentialValue,
) -> Result<(), PluginError> {
    use zeroize::Zeroize;
    let validator = compile_schema(schema)?;
    struct Sensitive(Value);
    impl Drop for Sensitive {
        fn drop(&mut self) {
            if let Value::String(text) = &mut self.0 {
                text.zeroize();
            }
        }
    }
    let value = Sensitive(Value::String(secret.expose_str().into()));
    if validator.is_valid(&value.0) {
        Ok(())
    } else {
        Err(PluginError::InvalidContract)
    }
}

fn valid_native_path(path: &str) -> bool {
    valid_relative_file_path(path)
        && path.split('/').all(|part| {
            let base = part
                .split('.')
                .next()
                .unwrap_or_default()
                .to_ascii_uppercase();
            !part.ends_with('.')
                && !matches!(base.as_str(), "CON" | "PRN" | "AUX" | "NUL")
                && !(base.len() == 4
                    && (base.starts_with("COM") || base.starts_with("LPT"))
                    && matches!(base.as_bytes()[3], b'1'..=b'9'))
        })
}

fn validate_native(
    native: &NativeExtensionV1,
    package_id: &str,
    version: &str,
) -> Result<(), PluginError> {
    if native.protocol_version != 1
        || native.routine.version != 1
        || !matches!(native.startup_envelope_version, 2 | 3)
    {
        return Err(PluginError::UnsupportedOperation);
    }
    if !valid_native_path(&native.entrypoint)
        || !valid_native_path(&native.configuration_schema_path)
        || native
            .native
            .as_ref()
            .is_some_and(|n| !valid_native_path(&n.relative_path))
        || matches!(native.routine.kind, NativeRoutineKindV1::RhinoYakBridge)
            != native.native.is_some()
        || native.secret_slots.len() > 32
    {
        return Err(PluginError::InvalidContract);
    }
    let mut fields = BTreeSet::new();
    for slot in &native.secret_slots {
        if !valid_domain_id(&slot.field_id)
            || !fields.insert(&slot.field_id)
            || !native.components.iter().any(|c| {
                matches!(c.kind.as_str(), "connector" | "provider") && c.id == slot.component_id
            })
        {
            return Err(PluginError::InvalidContract);
        }
    }
    let digest = format!("sha256:{}", "0".repeat(64));
    // Reuse the legacy validator strictly for common field semantics. Its V1
    // startup version is a validation profile, not the new extension's value.
    ReleaseManifestV1 {
        manifest_schema_version: 1,
        package_id: package_id.into(),
        plugin_version: version.parse().map_err(|_| PluginError::InvalidContract)?,
        release_sequence: 1,
        artifact_variant_id: "windows-x86_64".into(),
        platform: native.platform.clone(),
        host_contract: native.host_contract.clone(),
        agent_contract: native.agent_contract.clone(),
        startup_envelope_version: 1,
        entrypoint: native.entrypoint.clone(),
        module: native.module.clone(),
        components: native.components.clone(),
        mcp: native.mcp.clone(),
        software: native.software.clone(),
        adapter: native.adapter.clone(),
        connector_build_id: digest.clone(),
        tool_catalog_digest: digest.clone(),
        configuration_schema_version: native.configuration_schema_version,
        files_digest: digest.clone(),
        sbom_digest: digest,
        native: native.native.clone(),
    }
    .validate()
}

// An applicator involving secret fields cannot be projected by deletion. Keep
// ordinary-only constraints verbatim; fail closed for references, dependencies,
// object-wide counts/patterns or nested secrets that could change their meaning.
fn check_projection(
    value: &Value,
    secrets: &BTreeSet<String>,
    depth: usize,
    top: bool,
    same_object: bool,
) -> Result<(), PluginError> {
    if depth > 64 {
        return Err(PluginError::InvalidContract);
    }
    if let Some(object) = value.as_object() {
        for (key, child) in object {
            if !secrets.is_empty()
                && (matches!(key.as_str(), "$ref" | "$dynamicRef" | "$recursiveRef")
                    || same_object
                        && matches!(
                            key.as_str(),
                            "minProperties"
                                | "maxProperties"
                                | "propertyNames"
                                | "patternProperties"
                                | "unevaluatedProperties"
                        )
                    || same_object
                        && !top
                        && key == "additionalProperties"
                        && child != &Value::Bool(true))
            {
                return Err(PluginError::InvalidContract);
            }
            if !top && key == "writeOnly" && child == &Value::Bool(true) {
                return Err(PluginError::InvalidContract);
            }
            if key == "format" && child == "password" {
                return Err(PluginError::InvalidContract);
            }
            if !secrets.is_empty()
                && same_object
                && matches!(key.as_str(), "const" | "enum")
                && (child.is_object()
                    || child
                        .as_array()
                        .is_some_and(|a| a.iter().any(Value::is_object)))
            {
                return Err(PluginError::InvalidContract);
            }
            if !top
                && same_object
                && key == "required"
                && child.as_array().is_some_and(|a| {
                    a.iter()
                        .any(|v| v.as_str().is_some_and(|s| secrets.contains(s)))
                })
            {
                return Err(PluginError::InvalidContract);
            }
            if same_object
                && matches!(
                    key.as_str(),
                    "dependentRequired" | "dependentSchemas" | "dependencies"
                )
                && child.as_object().is_some_and(|m| {
                    m.iter().any(|(field, values)| {
                        secrets.contains(field)
                            || values.as_array().is_some_and(|a| {
                                a.iter()
                                    .any(|v| v.as_str().is_some_and(|s| secrets.contains(s)))
                            })
                    })
                })
            {
                return Err(PluginError::InvalidContract);
            }
            if key == "properties" {
                for (field, property) in child.as_object().ok_or(PluginError::InvalidContract)? {
                    if top && secrets.contains(field) {
                        continue;
                    }
                    if same_object && secrets.contains(field) {
                        return Err(PluginError::InvalidContract);
                    }
                    check_projection(property, secrets, depth + 1, false, false)?;
                }
            } else if matches!(key.as_str(), "$defs" | "definitions" | "patternProperties") {
                if let Some(map) = child.as_object() {
                    for property in map.values() {
                        check_projection(property, secrets, depth + 1, false, false)?;
                    }
                }
            } else if matches!(key.as_str(), "dependentSchemas" | "dependencies") {
                if let Some(map) = child.as_object() {
                    for dependency in map.values().filter(|v| !v.is_array()) {
                        check_projection(dependency, secrets, depth + 1, false, same_object)?;
                    }
                }
            } else if matches!(key.as_str(), "allOf" | "anyOf" | "oneOf") {
                if let Some(array) = child.as_array() {
                    for branch in array {
                        check_projection(branch, secrets, depth + 1, false, same_object)?;
                    }
                }
            } else if matches!(key.as_str(), "if" | "then" | "else" | "not") {
                check_projection(child, secrets, depth + 1, false, same_object)?;
            } else if matches!(
                key.as_str(),
                "items"
                    | "prefixItems"
                    | "additionalProperties"
                    | "unevaluatedProperties"
                    | "additionalItems"
                    | "unevaluatedItems"
                    | "contains"
                    | "propertyNames"
                    | "contentSchema"
            ) {
                check_projection(child, secrets, depth + 1, false, false)?;
            } else {
                // Descriptions/defaults/enum entries are data, not schemas.
            }
        }
    } else if let Some(array) = value.as_array() {
        for child in array {
            check_projection(child, secrets, depth + 1, false, false)?;
        }
    }
    Ok(())
}

/// Metadata is forwarded for presentation, so its data trees must not contain
/// any declared secret field. Inspect field identity, never guess secret strings.
fn reject_secret_fields_in_metadata(
    value: &Value,
    secrets: &BTreeSet<String>,
    depth: usize,
) -> Result<(), PluginError> {
    if depth > 64 {
        return Err(PluginError::InvalidContract);
    }
    if let Some(object) = value.as_object() {
        for (field, child) in object {
            if secrets.contains(field) {
                return Err(PluginError::InvalidContract);
            }
            reject_secret_fields_in_metadata(child, secrets, depth + 1)?;
        }
    } else if let Some(array) = value.as_array() {
        for child in array {
            reject_secret_fields_in_metadata(child, secrets, depth + 1)?;
        }
    }
    Ok(())
}

fn check_metadata(
    schema: &Value,
    secrets: &BTreeSet<String>,
    depth: usize,
) -> Result<(), PluginError> {
    if depth > 64 {
        return Err(PluginError::InvalidContract);
    }
    if let Some(object) = schema.as_object() {
        for (keyword, child) in object {
            if matches!(keyword.as_str(), "default" | "examples" | "example") {
                reject_secret_fields_in_metadata(child, secrets, depth + 1)?;
            }
            check_metadata(child, secrets, depth + 1)?;
        }
    } else if let Some(array) = schema.as_array() {
        for child in array {
            check_metadata(child, secrets, depth + 1)?;
        }
    }
    Ok(())
}

pub fn derive_configuration_rules(
    schema: &Value,
    slots: &[SecretSlotV1],
) -> Result<ConfigurationRules, PluginError> {
    compile_schema(schema)?;
    if schema["type"] != "object" || schema["additionalProperties"] != false || slots.len() > 32 {
        return Err(PluginError::InvalidContract);
    }
    let properties = schema["properties"]
        .as_object()
        .ok_or(PluginError::InvalidContract)?;
    let mut secrets = BTreeSet::new();
    for slot in slots {
        if !valid_domain_id(&slot.field_id)
            || !valid_domain_id(&slot.component_id)
            || !secrets.insert(slot.field_id.clone())
        {
            return Err(PluginError::InvalidContract);
        }
        let property = properties
            .get(&slot.field_id)
            .ok_or(PluginError::InvalidContract)?;
        if property["type"] != "string"
            || property["writeOnly"] != true
            || property["format"] != "password"
            || property.get("default").is_some()
            || property.get("example").is_some()
            || property.get("examples").is_some()
            || property.get("const").is_some()
            || property.get("enum").is_some()
        {
            return Err(PluginError::InvalidContract);
        }
        // Secret constraints are direct scalar schemas, never hidden references
        // or conditions; their original constraints remain authoritative.
        if property.as_object().is_none_or(|p| {
            p.keys().any(|k| {
                matches!(
                    k.as_str(),
                    "$ref"
                        | "$dynamicRef"
                        | "$recursiveRef"
                        | "if"
                        | "then"
                        | "else"
                        | "allOf"
                        | "anyOf"
                        | "oneOf"
                        | "not"
                )
            })
        }) {
            return Err(PluginError::InvalidContract);
        }
    }
    for (field, property) in properties {
        if (property["writeOnly"] == true || property["format"] == "password")
            != secrets.contains(field)
        {
            return Err(PluginError::InvalidContract);
        }
    }
    if !secrets.is_empty() {
        check_metadata(schema, &secrets, 0)?;
    }
    check_projection(schema, &secrets, 0, true, true)?;
    let mut ordinary_schema = schema.clone();
    let ordinary_properties = ordinary_schema["properties"]
        .as_object_mut()
        .ok_or(PluginError::InvalidContract)?;
    for field in &secrets {
        ordinary_properties.remove(field);
    }
    let mut required_secret_fields = Vec::new();
    if let Some(required) = schema.get("required") {
        let required = required.as_array().ok_or(PluginError::InvalidContract)?;
        let mut ordinary_required = Vec::new();
        for field in required {
            let field_id = field.as_str().ok_or(PluginError::InvalidContract)?;
            if !properties.contains_key(field_id) {
                return Err(PluginError::InvalidContract);
            }
            if secrets.contains(field_id) {
                required_secret_fields.push(field_id.to_owned());
            } else {
                ordinary_required.push(field.clone());
            }
        }
        if ordinary_required.is_empty() {
            ordinary_schema
                .as_object_mut()
                .ok_or(PluginError::InvalidContract)?
                .remove("required");
        } else {
            ordinary_schema["required"] = Value::Array(ordinary_required);
        }
    }
    // Omitting empty required also supports Draft 4, whose keyword is nonempty.
    compile_schema(&ordinary_schema)?;
    Ok(ConfigurationRules {
        configuration_schema: schema.clone(),
        ordinary_schema,
        required_secret_fields,
    })
}
