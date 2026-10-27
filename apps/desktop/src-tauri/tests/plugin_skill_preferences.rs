use desktop_core::plugins::skill_preferences::SkillPreferences;

#[test]
fn reconcile_preserves_existing_choices_and_enables_new_skills() {
    let mut choices = SkillPreferences::default();
    choices.reconcile(["alpha", "beta"]);
    assert!(choices.is_enabled("alpha"));
    assert!(choices.is_enabled("beta"));
    assert!(choices.set_enabled("alpha", false));
    choices.reconcile(["alpha", "gamma"]);
    assert!(!choices.is_enabled("alpha"));
    assert!(choices.is_enabled("gamma"));
    assert!(!choices.contains("beta"));
}

#[test]
fn removed_then_reintroduced_skill_is_new_and_unknown_cannot_be_changed() {
    let mut choices = SkillPreferences::default();
    choices.reconcile(["alpha"]);
    assert!(choices.set_enabled("alpha", false));
    assert!(!choices.set_enabled("unknown", true));
    choices.reconcile([]);
    choices.reconcile(["alpha"]);
    assert!(choices.is_enabled("alpha"));
}

#[test]
fn choices_survive_serialization_and_are_independent_between_packages() {
    let mut first = SkillPreferences::default();
    let mut second = SkillPreferences::default();
    first.reconcile(["shared"]);
    second.reconcile(["shared"]);
    first.set_enabled("shared", false);
    let restored: SkillPreferences =
        serde_json::from_slice(&serde_json::to_vec(&first).unwrap()).unwrap();
    assert!(!restored.is_enabled("shared"));
    assert!(second.is_enabled("shared"));
}

#[test]
fn disabling_package_preserves_skill_choices_until_it_is_enabled_again() {
    let mut choices = SkillPreferences::default();
    choices.reconcile(["alpha", "beta"]);
    assert!(choices.set_enabled("beta", false));
    assert!(!choices.enabled_by_preferences("alpha", false));
    assert!(!choices.enabled_by_preferences("beta", false));
    assert!(choices.is_enabled("alpha"));
    assert!(!choices.is_enabled("beta"));
    choices.reconcile(["alpha", "beta", "gamma"]);
    assert!(choices.is_enabled("gamma"));
    assert!(!choices.enabled_by_preferences("gamma", false));
    assert!(choices.enabled_by_preferences("alpha", true));
    assert!(!choices.enabled_by_preferences("beta", true));
    assert!(choices.enabled_by_preferences("gamma", true));
}

#[test]
fn adding_a_verified_skill_preserves_existing_disabled_choices() {
    let mut choices = SkillPreferences::default();
    choices.reconcile(["first"]);
    assert!(choices.set_enabled("first", false));
    choices.ensure_verified("second");
    assert!(!choices.is_enabled("first"));
    assert!(choices.is_enabled("second"));
}
