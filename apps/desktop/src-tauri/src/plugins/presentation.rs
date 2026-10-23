use schemars::JsonSchema;
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginPresentationV2 {
    pub name: String,
    pub description: Option<String>,
    pub version: Option<String>,
    pub author: Option<String>,
    pub category: String,
    pub icon_key: String,
}

pub fn presentation_for_manifest(
    manifest: &super::host::manifest::VerifiedPluginManifest,
) -> PluginPresentationV2 {
    PluginPresentationV2 {
        name: manifest.identity.package_id.clone(),
        description: manifest.manifest["description"].as_str().map(str::to_owned),
        version: manifest.identity.plugin_version.clone(),
        author: manifest.manifest["author"]["name"]
            .as_str()
            .map(str::to_owned),
        category: "Engineering Design".into(),
        icon_key: "plugin".into(),
    }
}
