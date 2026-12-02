//! In-memory Codex execution rules imported from `codex-rs/execpolicy-rules/src`.

mod absolute_path;
mod decision;
mod error;
mod executable_name;
mod policy;
pub mod rule;

pub use absolute_path::AbsolutePathBuf;
pub use decision::Decision;
pub use error::{Error, ErrorLocation, Result, TextPosition, TextRange};
pub use executable_name::{executable_lookup_key, executable_path_lookup_key};
pub use policy::{Evaluation, MatchOptions, Policy, RequirementsExecPolicy};
pub use rule::{
    NetworkRuleProtocol, PatternToken, PrefixPattern, PrefixRule, Rule, RuleMatch, RuleRef,
};
