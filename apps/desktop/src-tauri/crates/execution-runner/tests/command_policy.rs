use execution_runner::command_policy::{evaluate_command, rules};
use execution_runner::protocol::{Decision, PermissionProfile};

fn argv(args: &[&str]) -> Vec<String> {
    args.iter().map(ToString::to_string).collect()
}

#[test]
fn same_command_policy_for_both_reviewers() {
    let policy = rules::Policy::empty();
    let ordinary = argv(&[
        "powershell.exe",
        "-NoProfile",
        "-Command",
        "Write-Output hi",
    ]);
    let user = evaluate_command(&ordinary, PermissionProfile::AskUser, false, &policy);
    let automatic = evaluate_command(&ordinary, PermissionProfile::AutoReview, false, &policy);
    assert_eq!(user, automatic);
    assert_eq!(user.decision, Decision::Allow);
    assert!(!user.bypass_sandbox);
    assert!(
        evaluate_command(&ordinary, PermissionProfile::FullAccess, false, &policy).bypass_sandbox
    );
    assert_eq!(
        evaluate_command(&ordinary, PermissionProfile::AskUser, true, &policy).decision,
        Decision::NeedsApproval
    );
}

#[test]
fn windows_rules_apply_to_split_powershell_and_full_access() {
    let mut policy = rules::Policy::empty();
    policy
        .add_prefix_rule(&argv(&["Write-Output"]), rules::Decision::Allow)
        .unwrap();
    policy
        .add_prefix_rule(&argv(&["Get-Content"]), rules::Decision::Forbidden)
        .unwrap();
    let script = argv(&[
        "powershell.exe",
        "-NoProfile",
        "-Command",
        "Write-Output safe; Get-Content file.txt",
    ]);
    assert_eq!(
        evaluate_command(&script, PermissionProfile::FullAccess, false, &policy).decision,
        Decision::Forbidden
    );
    let allow = argv(&[
        "powershell.exe",
        "-NoProfile",
        "-Command",
        "Write-Output safe",
    ]);
    assert!(evaluate_command(&allow, PermissionProfile::AskUser, false, &policy).bypass_sandbox);
}
