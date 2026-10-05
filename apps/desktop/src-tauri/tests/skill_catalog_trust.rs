use std::path::PathBuf;

use desktop_core::skills::catalog::{build_signed_catalog, verify_catalog, SkillCatalogTrust};

fn roots() -> (PathBuf, PathBuf) {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    (
        root.join("../../backend/agent-server/skills"),
        root.join("resources/skills"),
    )
}

#[test]
fn rfem_source_files_match_signed_resource() {
    let (source, resources) = roots();
    let trusted = SkillCatalogTrust::production();
    let entries = verify_catalog(&resources, &trusted).expect("signed skill catalog");
    let rfem = entries
        .iter()
        .find(|item| item.id == "rfem-timber-engineering")
        .unwrap();
    assert_eq!(rfem.files.len(), 5);
    assert!(rfem
        .files
        .iter()
        .any(|file| file.relative_path == "SKILL.md"));
    for file in &rfem.files {
        assert_eq!(
            std::fs::read(source.join(&rfem.id).join(&file.relative_path)).unwrap(),
            std::fs::read(resources.join(&rfem.id).join(&file.relative_path)).unwrap(),
        );
    }
    let rebuilt = build_signed_catalog(&source, &resources, &trusted).unwrap();
    assert_eq!(
        rebuilt,
        std::fs::read(resources.join("catalog.v1.json")).unwrap()
    );
}

#[test]
fn tampered_catalog_is_rejected() {
    let (_, resources) = roots();
    let copy = tempfile::tempdir().unwrap();
    std::fs::create_dir_all(copy.path().join("rfem-timber-engineering/references")).unwrap();
    for file in walk_files(&resources) {
        let relative = file.strip_prefix(&resources).unwrap();
        let dest = copy.path().join(relative);
        std::fs::create_dir_all(dest.parent().unwrap()).unwrap();
        std::fs::copy(file, dest).unwrap();
    }
    std::fs::write(
        copy.path().join("rfem-timber-engineering/SKILL.md"),
        b"tampered",
    )
    .unwrap();
    assert!(verify_catalog(copy.path(), &SkillCatalogTrust::production()).is_err());
}

#[test]
fn wrong_publisher_and_modified_manifest_are_rejected() {
    let (_, resources) = roots();
    let copied = tempfile::tempdir().unwrap();
    copy_catalog(&resources, copied.path());
    let wrong = SkillCatalogTrust::from_key("another-skill-publisher".into(), [1; 32]);
    assert!(verify_catalog(copied.path(), &wrong).is_err());
    let catalog = copied.path().join("catalog.v1.json");
    let mut value: serde_json::Value =
        serde_json::from_slice(&std::fs::read(&catalog).unwrap()).unwrap();
    value["manifest"]["skills"][0]["name"] = serde_json::json!("forged");
    std::fs::write(&catalog, serde_json::to_vec(&value).unwrap()).unwrap();
    assert!(verify_catalog(copied.path(), &SkillCatalogTrust::production()).is_err());
}

#[test]
fn missing_file_and_unlisted_file_are_rejected() {
    let (_, resources) = roots();
    let copied = tempfile::tempdir().unwrap();
    copy_catalog(&resources, copied.path());
    let root = copied.path().join("rfem-timber-engineering");
    std::fs::remove_file(root.join("SKILL.md")).unwrap();
    assert!(verify_catalog(copied.path(), &SkillCatalogTrust::production()).is_err());
    copy_catalog(&resources, copied.path());
    std::fs::write(root.join("extra.md"), "unlisted").unwrap();
    assert!(verify_catalog(copied.path(), &SkillCatalogTrust::production()).is_err());
}

fn copy_catalog(from: &std::path::Path, into: &std::path::Path) {
    for file in walk_files(from) {
        let relative = file.strip_prefix(from).unwrap();
        let dest = into.join(relative);
        std::fs::create_dir_all(dest.parent().unwrap()).unwrap();
        std::fs::copy(file, dest).unwrap();
    }
}

fn walk_files(root: &std::path::Path) -> Vec<PathBuf> {
    let mut files = Vec::new();
    let mut dirs = vec![root.to_path_buf()];
    while let Some(dir) = dirs.pop() {
        for entry in std::fs::read_dir(dir).unwrap() {
            let path = entry.unwrap().path();
            if path.is_dir() {
                dirs.push(path);
            } else {
                files.push(path);
            }
        }
    }
    files
}
