use schemars::JsonSchema;
use serde::{Deserialize, Serialize};

use super::host::types::PluginError;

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

#[derive(Clone, Copy, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase")]
pub enum PluginIconV1 {
    DlubalRfem,
    Rhino,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginLinkV1 {
    pub label: String,
    pub url: String,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginPresentationV1 {
    pub icon_key: PluginIconV1,
    pub summary: String,
    pub overview: Vec<String>,
    pub publisher: Option<String>,
    pub links: Vec<PluginLinkV1>,
}

pub fn presentation_for(package_id: &str) -> Result<PluginPresentationV1, PluginError> {
    let presentation = match package_id {
        "dlubal-rfem" => PluginPresentationV1 {
            icon_key: PluginIconV1::DlubalRfem,
            summary: "连接本机 RFEM 6，向 Agent 提供工程分析能力。".into(),
            overview: vec![
                "检测本机 RFEM 6 的兼容状态。".into(),
                "通过受管理的 Provider 发现并使用 RFEM 工具。".into(),
            ],
            publisher: None,
            links: vec![],
        },
        "rhino" => PluginPresentationV1 {
            icon_key: PluginIconV1::Rhino,
            summary: "连接本机 Rhino 8 与 Grasshopper 建模能力。".into(),
            overview: vec![
                "检测本机 Rhino 8 与 Bridge 状态。".into(),
                "通过受管理的 Provider 发现并使用建模工具。".into(),
            ],
            publisher: None,
            links: vec![],
        },
        _ => return Err(PluginError::InvalidContract),
    };
    Ok(presentation)
}
