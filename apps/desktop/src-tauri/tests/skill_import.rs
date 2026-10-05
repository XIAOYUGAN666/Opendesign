use std::fs;

use desktop_core::skills::import::capture_local_import;

fn fixture(root: &std::path::Path) {
    fs::create_dir_all(root.join("references")).unwrap();
    fs::write(
        root.join("SKILL.md"),
        "---\nname: local-sample\ndescription: A local sample skill.\n---\n# Local\n",
    )
    .unwrap();
    fs::write(root.join("references/guide.md"), "first generation").unwrap();
}

#[test]
fn local_import_uses_an_immutable_private_snapshot() {
    let source = tempfile::tempdir().unwrap();
    let staging = tempfile::tempdir().unwrap();
    fixture(source.path());
    let pending = capture_local_import(source.path(), staging.path()).unwrap();
    assert_eq!(pending.skill.id, "local-sample");
    assert_eq!(pending.skill.files.len(), 2);
    fs::write(source.path().join("references/guide.md"), "changed").unwrap();
    assert_eq!(
        fs::read_to_string(pending.root.join("references/guide.md")).unwrap(),
        "first generation"
    );
    assert!(!pending.token.is_empty());
}

#[test]
fn invalid_local_import_has_no_side_effects() {
    let source = tempfile::tempdir().unwrap();
    let staging = tempfile::tempdir().unwrap();
    fs::write(source.path().join("SKILL.md"), "missing frontmatter").unwrap();
    assert!(capture_local_import(source.path(), staging.path()).is_err());
    assert_eq!(fs::read_dir(staging.path()).unwrap().count(), 0);
}

#[test]
fn excessive_local_import_is_rejected_before_staging() {
    let source = tempfile::tempdir().unwrap();
    let staging = tempfile::tempdir().unwrap();
    fixture(source.path());
    fs::write(
        source.path().join("references/oversized.md"),
        vec![b'x'; 8 * 1024 * 1024 + 1],
    )
    .unwrap();
    assert!(capture_local_import(source.path(), staging.path()).is_err());
    assert_eq!(fs::read_dir(staging.path()).unwrap().count(), 0);
}
