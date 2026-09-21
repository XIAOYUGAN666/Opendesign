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
