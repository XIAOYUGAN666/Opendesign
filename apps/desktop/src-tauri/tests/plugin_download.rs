use desktop_core::plugins::host::download::validated_release_redirect;

#[test]
fn only_the_explicit_credential_free_github_release_cdn_can_be_followed() {
    assert!(validated_release_redirect(
        "https://release-assets.githubusercontent.com/asset?signature=public-signed-url"
    )
    .is_ok());
    for url in [
        "http://release-assets.githubusercontent.com/asset",
        "https://user@release-assets.githubusercontent.com/asset",
        "https://release-assets.githubusercontent.com.attacker.example/asset",
        "https://127.0.0.1/asset",
        "https://release-assets.githubusercontent.com:8443/asset",
        "https://release-assets.githubusercontent.com/asset#fragment",
    ] {
        assert!(validated_release_redirect(url).is_err());
    }
}

#[test]
fn market_source_is_fixed_repository_and_immutable_commit_without_credentials() {
    use desktop_core::plugins::host::marketplace::{
        published_tree_paths, validated_marketplace_source_url,
    };
    let approved="https://raw.githubusercontent.com/XIAOYUGAN666/opendesign-plugins/1111111111111111111111111111111111111111/published/fixture-engineering/plugin.json";
    assert!(validated_marketplace_source_url(approved).is_ok());
    for denied in [
        approved.replace("https:", "http:"),
        approved.replace(
            "raw.githubusercontent.com",
            "raw.githubusercontent.com.attacker.example",
        ),
        approved.replace("https://", "https://user@"),
        approved.replace(
            "opendesign-plugins/1111111111111111111111111111111111111111",
            "opendesign-plugins/main",
        ),
        approved.replace("XIAOYUGAN666", "other"),
        format!("{approved}?token=x"),
        format!("{approved}#fragment"),
        approved.replace(
            "published/fixture-engineering",
            "plugins/fixture-engineering",
        ),
        approved.replace(
            "published/fixture-engineering",
            "published/../fixture-engineering",
        ),
        approved.replace(
            "raw.githubusercontent.com",
            "raw.githubusercontent.com:8443",
        ),
    ] {
        assert!(
            validated_marketplace_source_url(&denied).is_err(),
            "{denied}"
        );
    }
    assert!(published_tree_paths(br#"{"truncated":true,"tree":[]}"#).is_err());
    assert!(published_tree_paths(br#"{"truncated":false,"tree":[{"path":"published/p/plugin.json","mode":"120000","type":"blob"}]}"#).is_err());
    assert!(published_tree_paths(br#"{"truncated":false,"tree":[{"path":"published/p/plugin.json","mode":"100644","type":"blob"},{"path":"published/p/PLUGIN.json","mode":"100644","type":"blob"}]}"#).is_err());
}
