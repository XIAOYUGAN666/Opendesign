use std::{fs, path::PathBuf};

use desktop_core::skills::catalog::{
    build_signed_catalog, default_roots, generate_catalog, SkillCatalogTrust,
};

fn main() -> Result<(), String> {
    let (source, resources) = default_roots();
    if std::env::args().any(|arg| arg == "--check") {
        build_signed_catalog(&source, &resources, &SkillCatalogTrust::production())
            .map_err(|error| format!("skill resource check failed: {error:?}"))?;
        return Ok(());
    }
    let key_file = std::env::var_os("SKILL_SIGNING_KEY_FILE")
        .map(PathBuf::from)
        .ok_or("SKILL_SIGNING_KEY_FILE is required")?;
    let key = fs::read(key_file).map_err(|_| "skill signing key unavailable")?;
    let key: [u8; 32] = key.try_into().map_err(|_| "invalid skill signing key")?;
    generate_catalog(&source, &resources, &key)
        .map_err(|error| format!("skill catalog build failed: {error:?}"))?;
    Ok(())
}
