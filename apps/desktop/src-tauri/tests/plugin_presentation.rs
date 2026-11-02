use desktop_core::plugins::{host::manifest::parse_plugin_manifest, presentation::*};
use serde_json::json;

#[test]
fn metadata_uses_declared_roles_and_keeps_old_packages_valid() {
    let raw = json!({"$schema":"https://agent-plugins.org/schemas/1.0.0/plugin.schema.json","name":"sample","description":"old","extensions":{"com.openai":{"interface":{
        "displayName":"Sample UI","shortDescription":"short","developerName":"Team",
        "logo":"./assets/logo.svg","composerIcon":"./assets/small.svg",
        "websiteURL":"https://example.com","supportURL":"file:///private",
        "brandColor":"#123456", "defaultPrompt":"must not surface", "screenshots":["secret"]
    }}}});
    let manifest = parse_plugin_manifest(&serde_json::to_vec(&raw).unwrap()).unwrap();
    let p = project_presentation(&manifest, "source", |_| Ok(br##"<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><rect width="64" height="64" fill="#123456"/></svg>"##.to_vec())).unwrap();
    assert_eq!(p.name, "Sample UI");
    assert_eq!(p.description.as_deref(), Some("short"));
    let interface = p.interface.unwrap();
    assert_eq!(interface.assets.len(), 2);
    assert!(interface.links.contains_key("websiteURL"));
    assert!(!interface.links.contains_key("supportURL"));
    let text = serde_json::to_string(&interface).unwrap();
    assert!(!text.contains("screenshots"));
    assert!(!text.contains("defaultPrompt"));
    assert!(!text.contains("./assets"));
    let old = parse_plugin_manifest(
        br#"{"$schema":"https://agent-plugins.org/schemas/1.0.0/plugin.schema.json","name":"old"}"#,
    )
    .unwrap();
    assert_eq!(
        project_presentation(&old, "old", |_| panic!())
            .unwrap()
            .name,
        "old"
    );
}

#[test]
fn image_validation_blocks_external_svg_and_invalid_dimensions() {
    assert!(decode_icon("svg", br#"<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><image href="file:///private"/></svg>"#).is_err());
    assert!(decode_icon(
        "svg",
        br#"<svg xmlns="http://www.w3.org/2000/svg" width="9000" height="9000"/>"#
    )
    .is_err());
    assert!(decode_icon("png", b"not an image").is_err());
    assert!(asset_path("./assets/../../private.png").is_none());
    assert!(asset_path("https://example.com/icon.png").is_none());
}

#[test]
fn raster_formats_are_really_decoded_and_links_reject_credentials() {
    use std::io::Cursor;
    for (extension, format) in [
        ("png", image::ImageFormat::Png),
        ("jpg", image::ImageFormat::Jpeg),
        ("webp", image::ImageFormat::WebP),
    ] {
        let mut encoded = Cursor::new(Vec::new());
        image::DynamicImage::new_rgb8(64, 64)
            .write_to(&mut encoded, format)
            .unwrap();
        assert!(decode_icon(extension, encoded.get_ref())
            .unwrap()
            .starts_with(b"\x89PNG\r\n\x1a\n"));
        assert!(decode_icon(extension, &encoded.get_ref()[..encoded.get_ref().len() / 2]).is_err());
    }
    assert!(safe_link("https://example.com/support"));
    for value in [
        "file:///private",
        "javascript:alert(1)",
        "https://user:secret@example.com",
        "http://example.com",
    ] {
        assert!(!safe_link(value));
    }
}

#[test]
fn installed_image_bytes_are_bound_to_source_and_signed_inventory_errors_are_preserved() {
    use desktop_core::plugins::host::types::PluginError;
    let raw = br#"{"$schema":"https://agent-plugins.org/schemas/1.0.0/plugin.schema.json","name":"sample","extensions":{"com.openai":{"interface":{"logo":"./assets/icon.svg"}}}}"#;
    let manifest = parse_plugin_manifest(raw).unwrap();
    let first =
        project_presentation(&manifest, "installed-v1", |_| Ok(b"image bytes".to_vec())).unwrap();
    let second = project_presentation(&manifest, "installed-v2", |_| {
        Ok(b"new image bytes".to_vec())
    })
    .unwrap();
    let first = first.interface.unwrap();
    let second = second.interface.unwrap();
    assert_ne!(first.presentation_digest, second.presentation_digest);
    assert_ne!(first.assets["logo"].sha256, second.assets["logo"].sha256);
    assert_ne!(
        first.assets["logo"].asset_id,
        second.assets["logo"].asset_id
    );
    assert!(matches!(
        project_presentation(&manifest, "installed", |_| Err(PluginError::Tampered)),
        Err(PluginError::Tampered)
    ));
    assert!(
        project_presentation(&manifest, "old", |_| Err(PluginError::InvalidContract))
            .unwrap()
            .interface
            .unwrap()
            .assets
            .is_empty()
    );
}

#[test]
#[ignore = "requires an independently built candidate at PLUGIN_ASSET_CANDIDATE_ROOT"]
fn independent_candidate_images_decode_through_the_production_host() {
    let root = std::path::PathBuf::from(
        std::env::var_os("PLUGIN_ASSET_CANDIDATE_ROOT").expect("candidate root"),
    );
    let manifest =
        parse_plugin_manifest(&std::fs::read(root.join("plugin.json")).unwrap()).unwrap();
    let p = project_presentation(&manifest, "candidate", |path| {
        Ok(std::fs::read(root.join(path)).unwrap())
    })
    .unwrap();
    assert!(!p.interface.as_ref().unwrap().assets.is_empty());
    for role in ASSET_ROLES {
        if let Some(path) = interface_value(&manifest)[role]
            .as_str()
            .and_then(asset_path)
        {
            let bytes = decode_icon(
                path.rsplit('.').next().unwrap(),
                &std::fs::read(root.join(path)).unwrap(),
            )
            .unwrap();
            assert!(bytes.starts_with(b"\x89PNG\r\n\x1a\n"));
        }
    }
}

#[test]
fn category_requires_explicit_verified_manifest_metadata() {
    let manifest = parse_plugin_manifest(br#"{"$schema":"https://agent-plugins.org/schemas/1.0.0/plugin.schema.json","name":"uncategorized"}"#).unwrap();
    assert_eq!(category_for_manifest(&manifest), None);
    assert!(presentation_for_manifest(&manifest).category.is_empty());
    let raw = json!({"$schema":"https://agent-plugins.org/schemas/1.0.0/plugin.schema.json","name":"categorized","extensions":{"com.openai":{"interface":{"category":"Engineering Design"}}}});
    let manifest = parse_plugin_manifest(&serde_json::to_vec(&raw).unwrap()).unwrap();
    assert_eq!(
        category_for_manifest(&manifest).as_deref(),
        Some("Engineering Design")
    );
}
