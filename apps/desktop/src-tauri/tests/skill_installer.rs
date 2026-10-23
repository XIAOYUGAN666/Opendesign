use std::{fs, path::PathBuf};

use desktop_core::skills::{
    manager::SkillManager,
    types::{SkillInstallStateV1, SkillSourceV1, SkillTrustStateV1},
};

fn manager(data: &std::path::Path) -> SkillManager {
    let bundle = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("resources/skills");
    SkillManager::new(bundle, data.to_path_buf()).unwrap()
}

#[test]
fn install_is_idempotent_and_digest_bound() {
    let data = tempfile::tempdir().unwrap();
    let host = manager(data.path());
    let original = host.list().unwrap().remove(0);
    assert_eq!(original.install_state, SkillInstallStateV1::Available);
    assert!(host.host_snapshot().unwrap().skills.is_empty());
    let installed = host.install(&original.id, &original.digest, None).unwrap();
    let snapshot = host.host_snapshot().unwrap();
    assert_eq!(snapshot.skills.len(), 1);
    assert_eq!(snapshot.skills[0].digest.as_str(), installed.digest);
    assert!(snapshot.skills[0].trusted);
    assert_eq!(snapshot.skills[0].files.len(), installed.files.len());
    assert_eq!(installed.install_state, SkillInstallStateV1::Installed);
    assert_eq!(installed.trust_state, SkillTrustStateV1::NotRequired);
    assert_eq!(
        host.install(&original.id, &original.digest, None).unwrap(),
        installed
    );
    assert!(host.install(&original.id, "sha256:forged", None).is_err());
    let restarted = manager(data.path());
    assert_eq!(restarted.list().unwrap().remove(0), installed);
}

#[test]
fn local_install_requires_separate_digest_bound_trust() {
    let data = tempfile::tempdir().unwrap();
    let source = tempfile::tempdir().unwrap();
    fs::write(
        source.path().join("SKILL.md"),
        "---\nname: local-sample\ndescription: A local sample.\n---\n# Sample\n",
    )
    .unwrap();
    let host = manager(data.path());
    let pending = host.import_local(source.path()).unwrap();
    let installed = host
        .install(
            &pending.entry.id,
            &pending.entry.digest,
            Some(&pending.token),
        )
        .unwrap();
    assert_eq!(installed.source, SkillSourceV1::Local);
    assert_eq!(installed.trust_state, SkillTrustStateV1::Unconfirmed);
    assert!(
        !host
            .host_snapshot()
            .unwrap()
            .skills
            .iter()
            .find(|skill| skill.id.as_str() == installed.id)
            .unwrap()
            .trusted
    );
    assert!(host
        .confirm_local_trust(&installed.id, "sha256:forged", installed.revision)
        .is_err());
    let confirmed = host
        .confirm_local_trust(&installed.id, &installed.digest, installed.revision)
        .unwrap();
    assert_eq!(confirmed.trust_state, SkillTrustStateV1::Confirmed);
    assert!(
        host.host_snapshot()
            .unwrap()
            .skills
            .iter()
            .find(|skill| skill.id.as_str() == confirmed.id)
            .unwrap()
            .trusted
    );
    assert!(host
        .confirm_local_trust(&installed.id, &installed.digest, installed.revision)
        .is_err());
    fs::write(source.path().join("SKILL.md"), "source changed").unwrap();
    assert_eq!(
        manager(data.path())
            .list()
            .unwrap()
            .iter()
            .find(|item| item.id == "local-sample")
            .unwrap(),
        &confirmed
    );
}

#[test]
fn uninstall_waits_for_agent_ack_and_survives_restart() {
    let data = tempfile::tempdir().unwrap();
    let host = manager(data.path());
    let available = host.list().unwrap().remove(0);
    let installed = host
        .install(&available.id, &available.digest, None)
        .unwrap();
    let pending = host.uninstall(&installed.id, installed.revision).unwrap();
    assert!(host.host_snapshot().unwrap().skills.is_empty());
    assert_eq!(pending.install_state, SkillInstallStateV1::PendingUninstall);
    assert_eq!(
        manager(data.path()).list().unwrap().remove(0).install_state,
        SkillInstallStateV1::PendingUninstall
    );
    let returned = host.ack_uninstall(&pending.id, pending.revision).unwrap();
    assert_eq!(returned.install_state, SkillInstallStateV1::Available);
    assert_eq!(
        manager(data.path()).list().unwrap().remove(0).install_state,
        SkillInstallStateV1::Available
    );
}

#[test]
fn repair_required_skill_can_be_uninstalled_after_missing_copy() {
    let data = tempfile::tempdir().unwrap();
    let host = manager(data.path());
    let available = host.list().unwrap().remove(0);
    let installed = host
        .install(&available.id, &available.digest, None)
        .unwrap();
    let copy = data
        .path()
        .join("installed")
        .join(&installed.id)
        .join(installed.digest.strip_prefix("sha256:").unwrap());
    fs::remove_dir_all(copy).unwrap();
    assert_eq!(
        host.list().unwrap().remove(0).install_state,
        SkillInstallStateV1::RepairRequired
    );
    let pending = host.uninstall(&installed.id, installed.revision).unwrap();
    assert!(host.host_snapshot().unwrap().skills.is_empty());
    assert_eq!(
        host.ack_uninstall(&pending.id, pending.revision)
            .unwrap()
            .install_state,
        SkillInstallStateV1::Available
    );
}
