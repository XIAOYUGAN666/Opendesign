//! Adapt the Windows branches of Codex `core/src/exec_policy.rs` to the three profiles.

pub mod rules;
pub mod shell;

use self::rules::{Decision as RuleDecision, MatchOptions, Policy, RuleMatch};
use crate::protocol::{Decision, PermissionProfile};

#[derive(Debug, PartialEq, Eq)]
pub struct CommandDecision {
    pub decision: Decision,
    pub bypass_sandbox: bool,
}

pub fn evaluate_command(
    argv: &[String],
    profile: PermissionProfile,
    request_override: bool,
    policy: &Policy,
) -> CommandDecision {
    if argv.first().is_none_or(|program| program.trim().is_empty())
        || argv.iter().any(|arg| arg.contains('\0'))
    {
        return CommandDecision {
            decision: Decision::Forbidden,
            bypass_sandbox: false,
        };
    }
    let split = shell::split_powershell(argv);
    let fallback;
    let segments = match &split {
        Some(segments) => segments,
        None => {
            fallback = vec![argv.to_vec()];
            &fallback
        }
    };
    let full = profile == PermissionProfile::FullAccess;
    let check_unmatched = |segment: &[String]| {
        let risky = if split.is_some() {
            shell::is_dangerous_powershell_literal_words(segment)
                || shell::is_dangerous_powershell_words(segment)
        } else {
            shell::is_dangerous_command_windows(segment)
        };
        if risky && full {
            RuleDecision::Forbidden
        } else if risky || request_override && !full {
            RuleDecision::Prompt
        } else {
            RuleDecision::Allow
        }
    };
    let options = MatchOptions {
        resolve_host_executables: true,
    };
    let result = policy.check_multiple_with_options(segments.iter(), &check_unmatched, &options);
    let decision = match result.decision {
        RuleDecision::Allow => Decision::Allow,
        RuleDecision::Forbidden => Decision::Forbidden,
        RuleDecision::PromptUser => Decision::NeedsHumanApproval,
        RuleDecision::Prompt if full => Decision::Forbidden,
        RuleDecision::Prompt => Decision::NeedsApproval,
    };
    let bypass_sandbox = decision == Decision::Allow
        && (full
            || segments.iter().all(|segment| {
                policy
                    .matches_for_command_with_options(segment, None, &options)
                    .iter()
                    .any(|matched| {
                        !matches!(matched, RuleMatch::HeuristicsRuleMatch { .. })
                            && matched.decision() == RuleDecision::Allow
                    })
            }));
    CommandDecision {
        decision,
        bypass_sandbox,
    }
}
