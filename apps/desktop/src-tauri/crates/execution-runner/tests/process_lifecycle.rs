#![cfg(windows)]

use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Output};

use execution_runner::mxc::{CreateMxcCommandArgsParams, create_command_args, is_available};

fn powershell(script: &str) -> Vec<String> {
    vec![
        "powershell.exe".into(),
        "-NoProfile".into(),
        "-NonInteractive".into(),
        "-Command".into(),
        script.into(),
    ]
}

fn write_file(path: &Path) -> String {
    format!(
        "$ErrorActionPreference='Stop'; [IO.File]::WriteAllText('{}', 'mxc')",
        path.display().to_string().replace('\'', "''")
    )
}

fn run_sandbox(root: &Path, command: Vec<String>, writable: &[PathBuf]) -> Output {
    let mut env = std::env::vars().collect();
    let args = create_command_args(CreateMxcCommandArgsParams {
        command,
        sandbox_policy_cwd: root,
        writable: writable.to_vec(),
        readonly: Vec::new(),
        denied: Vec::new(),
        allow_loopback: false,
        env: &mut env,
    })
    .unwrap();
    Command::new(env!("CARGO_BIN_EXE_execution-runner"))
        .args(args)
        .env_clear()
        .envs(env)
        .current_dir(root)
        .output()
        .unwrap()
}

#[test]
fn native_mxc_enforces_workspace_writes_and_the_specific_extension() {
    assert!(is_available());
    let fixture = tempfile::tempdir().unwrap();
    let root = fixture.path().join("workspace");
    let outside = fixture.path().join("outside");
    fs::create_dir(&root).unwrap();
    fs::create_dir(&outside).unwrap();
    let inside_file = root.join("inside.txt");
    let outside_file = outside.join("outside.txt");

    let inside = run_sandbox(&root, powershell(&write_file(&inside_file)), &[]);
    assert!(
        inside.status.success(),
        "{}",
        String::from_utf8_lossy(&inside.stderr)
    );
    assert_eq!(fs::read(&inside_file).unwrap(), b"mxc");

    let denied = run_sandbox(&root, powershell(&write_file(&outside_file)), &[]);
    assert!(!denied.status.success());
    assert!(!outside_file.exists());

    let approved = run_sandbox(&root, powershell(&write_file(&outside_file)), &[outside]);
    assert!(
        approved.status.success(),
        "{}",
        String::from_utf8_lossy(&approved.stderr)
    );
    assert_eq!(fs::read(&outside_file).unwrap(), b"mxc");
}

#[test]
fn malformed_mxc_payload_does_not_run_a_host_command() {
    let fixture = tempfile::tempdir().unwrap();
    let output = Command::new(env!("CARGO_BIN_EXE_execution-runner"))
        .args([
            "--mxc-helper",
            "powershell.exe",
            "-Command",
            &write_file(&fixture.path().join("untouched.txt")),
        ])
        .output()
        .unwrap();
    assert!(!output.status.success());
    assert!(!fixture.path().join("untouched.txt").exists());
}

#[test]
fn workspace_junction_does_not_make_its_outside_target_writable() {
    let fixture = tempfile::tempdir().unwrap();
    let workspace = fixture.path().join("workspace");
    let outside = fixture.path().join("outside");
    fs::create_dir(&workspace).unwrap();
    fs::create_dir(&outside).unwrap();
    let link = workspace.join("linked");
    let create = format!(
        "$ErrorActionPreference='Stop'; New-Item -ItemType Junction -Path '{}' -Target '{}'",
        link.display().to_string().replace('\'', "''"),
        outside.display().to_string().replace('\'', "''"),
    );
    assert!(
        Command::new("powershell.exe")
            .args(["-NoProfile", "-NonInteractive", "-Command", &create])
            .output()
            .unwrap()
            .status
            .success()
    );
    let target = link.join("no-write.txt");
    assert_eq!(
        execution_runner::filesystem::resolve_path(&workspace, "linked/no-write.txt").unwrap(),
        dunce::canonicalize(&outside).unwrap().join("no-write.txt"),
    );
    let denied = run_sandbox(&workspace, powershell(&write_file(&target)), &[]);
    assert!(!outside.join("no-write.txt").exists());
    assert!(!denied.status.success());
}
