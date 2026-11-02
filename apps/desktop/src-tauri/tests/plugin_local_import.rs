use desktop_core::plugins::local_skill_package::{
    capture_local_package, read_local_skill_markdown, verify_local_package,
};
use std::fs;

#[test]
fn candidate_public_view_has_no_filesystem_paths_or_resource_bytes() {
    use desktop_core::plugins::local_skill_package::{candidate_view, capture_local_package};
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("source");
    skill(&source, "first");
    let candidate = capture_local_package(&source, &temp.path().join("staging")).unwrap();
    let json = serde_json::to_value(candidate_view(&candidate)).unwrap();
    assert_eq!(json["skills"][0]["skillId"], "first");
    assert!(json.get("root").is_none());
    assert!(!json
        .to_string()
        .contains(&temp.path().to_string_lossy().to_string()));
    assert!(json["skills"][0].get("files").is_none());
}

#[test]
fn local_package_public_view_contains_only_safe_user_facing_data() {
    use desktop_core::plugins::local_skill_package::{package_view, LocalPackageStore};
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("source");
    skill(&source, "first");
    let store = LocalPackageStore::open(temp.path().join("store")).unwrap();
    let candidate = store.capture(&source, None).unwrap();
    let record = store
        .confirm(&candidate.token, &candidate.digest, None)
        .unwrap();
    let json = serde_json::to_value(package_view(&record)).unwrap();
    assert_eq!(json["packageId"], record.id);
    assert_eq!(json["skills"][0]["skillId"], "first");
    assert!(json.get("versionToken").is_none());
    assert!(!json
        .to_string()
        .contains(&temp.path().to_string_lossy().to_string()));
}

#[test]
fn installed_skill_preview_is_revision_checked_and_integrity_checked() {
    use desktop_core::plugins::local_skill_package::LocalPackageStore;
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("source");
    skill(&source, "first");
    let store = LocalPackageStore::open(temp.path().join("store")).unwrap();
    let candidate = store.capture(&source, None).unwrap();
    let record = store
        .confirm(&candidate.token, &candidate.digest, None)
        .unwrap();
    assert!(store
        .read_skill(&record.id, record.revision, "first")
        .unwrap()
        .contains("name: first"));
    assert!(store
        .read_skill(&record.id, record.revision + 1, "first")
        .is_err());
    fs::write(candidate.root.join("first/SKILL.md"), b"tampered").unwrap();
    assert!(store
        .read_skill(&record.id, record.revision, "first")
        .is_err());
}

#[test]
fn trusted_package_update_preserves_preferences_and_failed_confirmation_keeps_old_version() {
    use desktop_core::plugins::local_skill_package::LocalPackageStore;
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("source");
    skill(&source.join("first"), "first");
    skill(&source.join("second"), "second");
    let root = temp.path().join("store");
    let store = LocalPackageStore::open(root.clone()).unwrap();
    let candidate = store.capture(&source, None).unwrap();
    assert!(store.list().unwrap().is_empty());
    let package = store
        .confirm(&candidate.token, &candidate.digest, None)
        .unwrap();
    assert!(package.preferences.is_enabled("first"));
    let package = store
        .set_skill_enabled(&package.id, package.revision, "first", false)
        .unwrap();
    let old_digest = package.digest.clone();
    fs::write(
        source.join("first/SKILL.md"),
        b"---\nname: first\ndescription: Updated\n---\nChanged\n",
    )
    .unwrap();
    let update = store.capture(&source, Some(&package.id)).unwrap();
    assert!(store
        .confirm(&update.token, "sha256:bad", Some(package.revision))
        .is_err());
    assert_eq!(store.list().unwrap()[0].digest, old_digest);
    let updated = store
        .confirm(&update.token, &update.digest, Some(package.revision))
        .unwrap();
    assert!(!updated.preferences.is_enabled("first"));
    assert!(updated.preferences.is_enabled("second"));
    drop(store);
    let reopened = LocalPackageStore::open(root).unwrap();
    assert_eq!(reopened.list().unwrap()[0], updated);
}

#[test]
fn package_switch_keeps_choices_and_removed_skills_return_enabled() {
    use desktop_core::plugins::local_skill_package::LocalPackageStore;
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("source");
    skill(&source.join("first"), "first");
    skill(&source.join("second"), "second");
    let store = LocalPackageStore::open(temp.path().join("store")).unwrap();
    let candidate = store.capture(&source, None).unwrap();
    let package = store
        .confirm(&candidate.token, &candidate.digest, None)
        .unwrap();
    let package = store
        .set_skill_enabled(&package.id, package.revision, "first", false)
        .unwrap();
    let package = store
        .set_enabled(&package.id, package.revision, false)
        .unwrap();
    assert!(!package
        .preferences
        .enabled_by_preferences("second", package.enabled));
    let package = store
        .set_enabled(&package.id, package.revision, true)
        .unwrap();
    assert!(!package.preferences.is_enabled("first"));
    fs::remove_dir_all(source.join("first")).unwrap();
    let candidate = store.capture(&source, Some(&package.id)).unwrap();
    let package = store
        .confirm(&candidate.token, &candidate.digest, Some(package.revision))
        .unwrap();
    assert!(!package.preferences.contains("first"));
    skill(&source.join("first"), "first");
    let candidate = store.capture(&source, Some(&package.id)).unwrap();
    let package = store
        .confirm(&candidate.token, &candidate.digest, Some(package.revision))
        .unwrap();
    assert!(package.preferences.is_enabled("first"));
}

#[test]
fn installed_package_cannot_be_used_after_content_tampering() {
    use desktop_core::plugins::local_skill_package::LocalPackageStore;
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("source");
    skill(&source, "first");
    let store = LocalPackageStore::open(temp.path().join("store")).unwrap();
    let candidate = store.capture(&source, None).unwrap();
    store
        .confirm(&candidate.token, &candidate.digest, None)
        .unwrap();
    fs::write(candidate.root.join("first/SKILL.md"), b"tampered").unwrap();
    assert!(store.list().is_err());
}

#[test]
fn candidate_can_be_previewed_and_cancelled_without_changing_installed_package() {
    use desktop_core::plugins::local_skill_package::LocalPackageStore;
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("source");
    skill(&source, "first");
    let store = LocalPackageStore::open(temp.path().join("store")).unwrap();
    let candidate = store.capture(&source, None).unwrap();
    assert!(store
        .preview(&candidate.token, "first")
        .unwrap()
        .contains("name: first"));
    store.cancel(&candidate.token).unwrap();
    assert!(!candidate.root.exists());
    assert!(store
        .confirm(&candidate.token, &candidate.digest, None)
        .is_err());
    assert!(store.list().unwrap().is_empty());
    assert!(source.join("SKILL.md").is_file());
}

#[test]
fn only_trusted_enabled_package_skills_are_projected_for_runtime() {
    use desktop_core::plugins::local_skill_package::LocalPackageStore;
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("source");
    skill(&source.join("first"), "first");
    skill(&source.join("second"), "second");
    let store = LocalPackageStore::open(temp.path().join("store")).unwrap();
    let candidate = store.capture(&source, None).unwrap();
    assert!(store.active_skills().unwrap().is_empty());
    let package = store
        .confirm(&candidate.token, &candidate.digest, None)
        .unwrap();
    assert!(!package.enabled);
    assert!(store.active_skills().unwrap().is_empty());
    let package = store
        .set_enabled(&package.id, package.revision, true)
        .unwrap();
    let package = store
        .set_skill_enabled(&package.id, package.revision, "first", false)
        .unwrap();
    let entries = store.active_skills().unwrap();
    assert_eq!(entries.len(), 1);
    assert_eq!(entries[0].package_id, package.id);
    assert_eq!(entries[0].skill.id, "second");
    store
        .set_enabled(&package.id, package.revision, false)
        .unwrap();
    assert!(store.active_skills().unwrap().is_empty());
}

#[test]
fn update_candidate_cannot_be_confirmed_against_a_different_revision() {
    use desktop_core::plugins::local_skill_package::LocalPackageStore;
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("source");
    skill(&source, "first");
    let store = LocalPackageStore::open(temp.path().join("store")).unwrap();
    let initial = store.capture(&source, None).unwrap();
    let package = store
        .confirm(&initial.token, &initial.digest, None)
        .unwrap();
    let update = store.capture(&source, Some(&package.id)).unwrap();
    let changed = store
        .set_enabled(&package.id, package.revision, false)
        .unwrap();
    assert!(store
        .confirm(&update.token, &update.digest, Some(changed.revision))
        .is_err());
    assert!(!store.list().unwrap()[0].enabled);
}

#[test]
fn confirmation_can_be_read_back_by_exact_candidate_after_restart() {
    use desktop_core::plugins::local_skill_package::LocalPackageStore;
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("source");
    skill(&source, "first");
    let root = temp.path().join("store");
    let store = LocalPackageStore::open(root.clone()).unwrap();
    let candidate = store.capture(&source, None).unwrap();
    let record = store
        .confirm(&candidate.token, &candidate.digest, None)
        .unwrap();
    drop(store);
    let store = LocalPackageStore::open(root).unwrap();
    assert_eq!(
        store
            .reconcile_confirmation(&candidate.token, &candidate.digest)
            .unwrap(),
        Some(record)
    );
    assert!(store
        .reconcile_confirmation(&candidate.token, "sha256:incorrect")
        .unwrap()
        .is_none());
}

#[test]
fn uninstall_intent_is_durable_until_acknowledged() {
    use desktop_core::plugins::local_skill_package::LocalPackageStore;
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("source");
    skill(&source, "first");
    let root = temp.path().join("store");
    let store = LocalPackageStore::open(root.clone()).unwrap();
    let candidate = store.capture(&source, None).unwrap();
    let record = store
        .confirm(&candidate.token, &candidate.digest, None)
        .unwrap();
    fs::write(
        source.join("SKILL.md"),
        b"---\nname: first\ndescription: Updated\n---\nChanged\n",
    )
    .unwrap();
    let update = store.capture(&source, Some(&record.id)).unwrap();
    let record = store
        .confirm(&update.token, &update.digest, Some(record.revision))
        .unwrap();
    let pending = store
        .prepare_uninstall(&record.id, record.revision)
        .unwrap();
    assert!(pending.uninstall_pending);
    assert!(store.active_skills().unwrap().is_empty());
    drop(store);
    let store = LocalPackageStore::open(root).unwrap();
    assert!(store.list().unwrap()[0].uninstall_pending);
    assert!(store
        .finish_uninstall(&record.id, pending.revision + 1)
        .is_err());
    store
        .finish_uninstall(&record.id, pending.revision)
        .unwrap();
    assert!(store.list().unwrap().is_empty());
    assert!(!candidate.root.exists());
    assert!(!update.root.exists());
    assert!(source.join("SKILL.md").exists());
}

fn skill(path: &std::path::Path, name: &str) {
    fs::create_dir_all(path).unwrap();
    fs::write(
        path.join("SKILL.md"),
        format!("---\nname: {name}\ndescription: Test skill\n---\n# Test\n"),
    )
    .unwrap();
}

#[test]
fn captures_a_single_skill_and_a_multi_skill_package() {
    let temp = tempfile::tempdir().unwrap();
    let single = temp.path().join("single");
    let multi = temp.path().join("multi");
    let staging = temp.path().join("staging");
    skill(&single, "first");
    skill(&multi.join("one"), "first");
    skill(&multi.join("two"), "second");

    let one = capture_local_package(&single, &staging).unwrap();
    assert_eq!(one.skills.len(), 1);
    assert_eq!(one.skills[0].id, "first");
    let two = capture_local_package(&multi, &staging).unwrap();
    assert_eq!(
        two.skills.iter().map(|s| s.id.as_str()).collect::<Vec<_>>(),
        ["first", "second"]
    );
    assert_ne!(one.token, two.token);
}

#[test]
fn captures_private_bytes_and_rejects_duplicate_skill_names() {
    let temp = tempfile::tempdir().unwrap();
    let multi = temp.path().join("multi");
    let staging = temp.path().join("staging");
    skill(&multi.join("one"), "first");
    skill(&multi.join("two"), "second");
    let captured = capture_local_package(&multi, &staging).unwrap();
    fs::write(multi.join("one/SKILL.md"), b"changed").unwrap();
    assert_ne!(
        fs::read(captured.root.join("first/SKILL.md")).unwrap(),
        b"changed"
    );

    let duplicate = temp.path().join("duplicate");
    skill(&duplicate.join("one"), "first");
    skill(&duplicate.join("two"), "first");
    assert!(capture_local_package(&duplicate, &staging).is_err());
}

#[test]
fn candidate_digest_covers_resources_and_invalid_input_is_not_staged() {
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("skill");
    let staging = temp.path().join("staging");
    skill(&source, "first");
    fs::write(source.join("reference.md"), b"first version").unwrap();
    let first = capture_local_package(&source, &staging).unwrap();
    fs::write(source.join("reference.md"), b"second version").unwrap();
    let second = capture_local_package(&source, &staging).unwrap();
    assert_ne!(first.digest, second.digest);
    assert_eq!(
        fs::read(first.root.join("first/reference.md")).unwrap(),
        b"first version"
    );

    let invalid = temp.path().join("invalid");
    fs::create_dir(&invalid).unwrap();
    fs::write(invalid.join("unexpected.txt"), b"not a skill").unwrap();
    let before = fs::read_dir(&staging).unwrap().count();
    assert!(capture_local_package(&invalid, &staging).is_err());
    assert_eq!(fs::read_dir(&staging).unwrap().count(), before);
}

#[test]
fn candidate_verification_rejects_staged_content_changes() {
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("skill");
    let staging = temp.path().join("staging");
    skill(&source, "first");
    let candidate = capture_local_package(&source, &staging).unwrap();
    assert!(verify_local_package(&candidate).is_ok());
    fs::write(candidate.root.join("first/SKILL.md"), b"tampered").unwrap();
    assert!(verify_local_package(&candidate).is_err());
}

#[test]
fn preview_reads_only_a_verified_skill_in_the_candidate() {
    let temp = tempfile::tempdir().unwrap();
    let source = temp.path().join("skill");
    let staging = temp.path().join("staging");
    skill(&source, "first");
    let candidate = capture_local_package(&source, &staging).unwrap();
    assert!(read_local_skill_markdown(&candidate, "first")
        .unwrap()
        .contains("name: first"));
    assert!(read_local_skill_markdown(&candidate, "../first").is_err());
    fs::write(candidate.root.join("first/SKILL.md"), b"changed").unwrap();
    assert!(read_local_skill_markdown(&candidate, "first").is_err());
}
