use std::path::PathBuf;

use desktop_core::skills::manager::SkillManager;
use desktop_core::skills::types::{SkillInstallStateV1, SkillSourceV1};

#[test]
fn uninstalled_bundled_skill_is_visible_and_previewable() {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let data = tempfile::tempdir().unwrap();
    let manager =
        SkillManager::new(root.join("resources/skills"), data.path().to_path_buf()).unwrap();
    let items = manager.list().unwrap();
    let rfem = items
        .iter()
        .find(|item| item.id == "rfem-timber-engineering")
        .unwrap();
    assert_eq!(rfem.install_state, SkillInstallStateV1::Available);
    assert_eq!(rfem.source, SkillSourceV1::Bundled);
    assert_eq!(rfem.name, "RFEM Timber Engineering");
    assert_eq!(rfem.files.len(), 5);
    let skill_file = rfem
        .files
        .iter()
        .find(|item| item.display_name == "SKILL.md")
        .unwrap();
    let content = manager.read_file(&rfem.id, &skill_file.id, None).unwrap();
    assert!(content
        .text
        .as_deref()
        .unwrap()
        .contains("RFEM Timber Engineering"));
    assert_eq!(manager.list().unwrap(), items);
}

#[test]
fn raw_path_is_not_a_file_id() {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let data = tempfile::tempdir().unwrap();
    let manager =
        SkillManager::new(root.join("resources/skills"), data.path().to_path_buf()).unwrap();
    assert!(manager
        .read_file("rfem-timber-engineering", "SKILL.md", None)
        .is_err());
    assert!(manager
        .read_file("rfem-timber-engineering", "../../SKILL.md", None)
        .is_err());
}
