use std::{fs, path::Path};

use anyhow::{Context, Result};

use crate::domain::provider_manifest::ProviderManifest;

pub fn list_provider_manifests_from(root: &Path) -> Result<Vec<ProviderManifest>> {
    let mut manifests = vec![];
    if !root.exists() {
        return Ok(manifests);
    }

    for entry in fs::read_dir(root)
        .with_context(|| format!("Failed to read provider catalog root: {}", root.display()))?
    {
        let entry = entry?;
        if !entry.file_type()?.is_dir() {
            continue;
        }
        let manifest_path = entry.path().join("manifest.json");
        if !manifest_path.exists() {
            continue;
        }
        manifests.push(ProviderManifest::from_path(&manifest_path)?);
    }

    manifests.sort_by(|left, right| left.id.cmp(&right.id));
    Ok(manifests)
}
