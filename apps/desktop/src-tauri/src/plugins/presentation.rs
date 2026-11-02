use super::host::{manifest::VerifiedPluginManifest, trust::sha256, types::PluginError};
use schemars::JsonSchema;
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, io::Cursor};

pub const MAX_ASSET_BYTES: usize = 1024 * 1024;
pub const ASSET_ROLES: [&str; 4] = ["composerIcon", "composerIconDark", "logo", "logoDark"];
pub const LINK_ROLES: [&str; 4] = [
    "websiteURL",
    "supportURL",
    "privacyPolicyURL",
    "termsOfServiceURL",
];

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginAssetV1 {
    pub asset_id: String,
    pub sha256: String,
    pub mime_type: String,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginInterfaceV1 {
    pub presentation_digest: String,
    pub long_description: Option<String>,
    pub capabilities: Vec<String>,
    pub brand_color: Option<String>,
    pub brand_color_dark: Option<String>,
    pub links: BTreeMap<String, String>,
    pub assets: BTreeMap<String, PluginAssetV1>,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginAssetDataV1 {
    pub package_id: String,
    pub presentation_digest: String,
    pub asset_id: String,
    pub data_uri: String,
}

#[derive(Clone, Debug, Serialize, Deserialize, JsonSchema)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PluginPresentationV2 {
    pub name: String,
    pub description: Option<String>,
    pub version: Option<String>,
    pub author: Option<String>,
    pub category: String,
    pub icon_key: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub interface: Option<PluginInterfaceV1>,
}

pub fn category_for_manifest(
    manifest: &super::host::manifest::VerifiedPluginManifest,
) -> Option<String> {
    text(&interface_value(manifest)["category"], 128)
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
        category: category_for_manifest(manifest).unwrap_or_default(),
        icon_key: "plugin".into(),
        interface: None,
    }
}

fn text(value: &serde_json::Value, max: usize) -> Option<String> {
    let s = value.as_str()?.trim();
    (!s.is_empty()
        && s.len() <= max
        && !s.chars().any(|c| c.is_control() && c != '\n' && c != '\t'))
    .then(|| s.to_owned())
}

pub fn safe_link(value: &str) -> bool {
    value.len() <= 1024
        && url::Url::parse(value).is_ok_and(|u| {
            u.scheme() == "https"
                && u.host_str().is_some()
                && u.username().is_empty()
                && u.password().is_none()
        })
}

pub fn asset_path(value: &str) -> Option<&str> {
    let path = value.strip_prefix("./")?;
    (path.starts_with("assets/")
        && super::host::types::valid_relative_file_path(path)
        && matches!(
            path.rsplit('.').next()?,
            "png" | "jpg" | "jpeg" | "webp" | "svg"
        ))
    .then_some(path)
}

pub fn interface_value(manifest: &VerifiedPluginManifest) -> &serde_json::Value {
    &manifest.manifest["extensions"]["com.openai"]["interface"]
}

/// Native raster output only. SVG cannot load filesystem, network, fonts or embedded images.
pub fn decode_icon(extension: &str, bytes: &[u8]) -> Result<Vec<u8>, PluginError> {
    let invalid = || PluginError::InvalidContract;
    if bytes.is_empty() || bytes.len() > MAX_ASSET_BYTES {
        return Err(invalid());
    }
    let png = if extension == "svg" {
        let xml = std::str::from_utf8(bytes).map_err(|_| invalid())?;
        let doc = roxmltree::Document::parse(xml).map_err(|_| invalid())?;
        if doc.descendants().count() > 4096
            || doc.descendants().any(|n| {
                n.is_element()
                    && (matches!(
                        n.tag_name().name(),
                        "script" | "foreignObject" | "image" | "feImage" | "text" | "use"
                    ) || n
                        .attributes()
                        .any(|a| a.name().starts_with("on") || matches!(a.name(), "href" | "src")))
            })
        {
            return Err(invalid());
        }
        let options = resvg::usvg::Options {
            image_href_resolver: resvg::usvg::ImageHrefResolver {
                resolve_data: Box::new(|_, _, _| None),
                resolve_string: Box::new(|_, _| None),
            },
            ..Default::default()
        };
        let tree = resvg::usvg::Tree::from_data(bytes, &options).map_err(|_| invalid())?;
        let size = tree.size();
        let width = size.width();
        let height = size.height();
        if width != height || !(48.0..=4096.0).contains(&width) {
            return Err(invalid());
        }
        // Bound raster work to the largest UI icon, irrespective of source dimensions.
        let mut pixmap = resvg::tiny_skia::Pixmap::new(256, 256).ok_or_else(invalid)?;
        resvg::render(
            &tree,
            resvg::tiny_skia::Transform::from_scale(256.0 / width, 256.0 / height),
            &mut pixmap.as_mut(),
        );
        pixmap.encode_png().map_err(|_| invalid())?
    } else {
        let format = match extension {
            "png" => image::ImageFormat::Png,
            "jpg" | "jpeg" => image::ImageFormat::Jpeg,
            "webp" => image::ImageFormat::WebP,
            _ => return Err(invalid()),
        };
        if image::guess_format(bytes).map_err(|_| invalid())? != format {
            return Err(invalid());
        }
        let mut reader = image::ImageReader::with_format(Cursor::new(bytes), format);
        let mut limits = image::Limits::default();
        limits.max_image_width = Some(4096);
        limits.max_image_height = Some(4096);
        limits.max_alloc = Some(80 * 1024 * 1024);
        reader.limits(limits);
        let img = reader.decode().map_err(|_| invalid())?;
        if img.width() != img.height() || img.width() < 48 {
            return Err(invalid());
        }
        let mut out = Cursor::new(Vec::new());
        img.thumbnail(256, 256)
            .write_to(&mut out, image::ImageFormat::Png)
            .map_err(|_| invalid())?;
        out.into_inner()
    };
    if png.len() > MAX_ASSET_BYTES {
        return Err(invalid());
    }
    Ok(png)
}

pub fn project_presentation(
    manifest: &VerifiedPluginManifest,
    source_digest: &str,
    mut read: impl FnMut(&str) -> Result<Vec<u8>, PluginError>,
) -> Result<PluginPresentationV2, PluginError> {
    let mut result = presentation_for_manifest(manifest);
    let ui = interface_value(manifest);
    if !ui.is_object() {
        return Ok(result);
    }
    result.name = text(&ui["displayName"], 128).unwrap_or(result.name);
    result.description = text(&ui["shortDescription"], 512).or(result.description);
    result.author = text(&ui["developerName"], 128).or(result.author);
    result.category = text(&ui["category"], 128).unwrap_or(result.category);
    let digest = sha256(&[manifest.original_bytes(), source_digest.as_bytes()].concat());
    let mut assets = BTreeMap::new();
    for role in ASSET_ROLES {
        if let Some(path) = ui[role].as_str().and_then(asset_path) {
            match read(path) {
                Ok(bytes) => {
                    // Decoding is deferred to the bounded asset command.
                    if bytes.len() <= MAX_ASSET_BYTES {
                        assets.insert(
                            role.into(),
                            PluginAssetV1 {
                                asset_id: sha256(format!("{digest}:{role}").as_bytes()),
                                sha256: sha256(&bytes),
                                mime_type: "image/png".into(),
                            },
                        );
                    }
                }
                Err(PluginError::InvalidContract) => {}
                Err(error) => return Err(error),
            }
        }
    }
    let color = |key: &str| {
        ui[key]
            .as_str()
            .filter(|s| {
                s.len() == 7 && s.starts_with('#') && s[1..].bytes().all(|b| b.is_ascii_hexdigit())
            })
            .map(str::to_owned)
    };
    let links = LINK_ROLES
        .into_iter()
        .filter_map(|role| {
            ui[role]
                .as_str()
                .filter(|s| safe_link(s))
                .map(|s| (role.into(), s.into()))
        })
        .collect();
    result.interface = Some(PluginInterfaceV1 {
        presentation_digest: digest,
        long_description: text(&ui["longDescription"], 8192),
        capabilities: ui["capabilities"]
            .as_array()
            .map(|v| v.iter().take(32).filter_map(|s| text(s, 128)).collect())
            .unwrap_or_default(),
        brand_color: color("brandColor"),
        brand_color_dark: color("brandColorDark"),
        links,
        assets,
    });
    Ok(result)
}
