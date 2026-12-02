//! The Windows decision path uses the PowerShell parser and command checks from
//! Codex `codex-rs/shell-command/src/{powershell,command_safety}`.

mod powershell_tree_sitter;
mod windows_dangerous_commands;

pub use windows_dangerous_commands::is_dangerous_command_windows;
pub(crate) use windows_dangerous_commands::{
    is_dangerous_powershell_literal_words, is_dangerous_powershell_words,
};

pub fn split_powershell(command: &[String]) -> Option<Vec<Vec<String>>> {
    let name = command.first()?.rsplit(['\\', '/']).next()?;
    if !["powershell.exe", "pwsh.exe", "powershell", "pwsh"]
        .iter()
        .any(|candidate| name.eq_ignore_ascii_case(candidate))
    {
        return None;
    }
    let mut args = &command[1..];
    while let [flag, rest @ ..] = args {
        if ["-Command", "-c"]
            .iter()
            .any(|alias| flag.eq_ignore_ascii_case(alias))
        {
            let [script] = rest else { return None };
            let commands = powershell_tree_sitter::try_parse_powershell_commands(script)?;
            return windows_dangerous_commands::powershell_commands_are_independent(
                script, &commands,
            )
            .then_some(commands);
        }
        if !["-NoProfile", "-NoLogo", "-NonInteractive"]
            .iter()
            .any(|allowed| flag.eq_ignore_ascii_case(allowed))
        {
            return None;
        }
        args = rest;
    }
    None
}
