#[cfg(windows)]
use desktop_core::plugins::rhino::yak::{SystemYakRunner, YakClient};
use desktop_core::plugins::rhino::{
    state::{
        recover_native_install, CommittedNativeIdentity, JournalPhase, NativeIdentityV1,
        NativeInstallJournalV1, NativeRecoveryAction, ReleaseIdentityV1,
    },
    yak::{
        build_command, parse_yak_list, parse_yak_list_bytes, YakAction, YakPackageV1,
        MAX_YAK_OUTPUT,
    },
};
use semver::Version;
use std::{
    fs,
    path::PathBuf,
    sync::{Arc, Mutex},
};

const YAK_EXE: &str = r"C:\fixture\Rhino 8\System\Yak.exe";
const YAK_FILE: &str = r"C:\fixture\staging\rhino-mcp-bridge-0.1.0-rh8-win.yak";

#[test]
fn install_list_and_uninstall_are_fixed_non_shell_invocations() {
    let install = build_command(YAK_EXE, YakAction::Install(PathBuf::from(YAK_FILE)));
    assert_eq!(install.executable, PathBuf::from(YAK_EXE));
    assert_eq!(install.arguments, ["install", YAK_FILE]);
    assert!(!install.use_shell);

    let list = build_command(YAK_EXE, YakAction::List);
    assert_eq!(list.executable, PathBuf::from(YAK_EXE));
    assert_eq!(list.arguments, ["list"]);
    assert!(!list.use_shell);

    let uninstall = build_command(YAK_EXE, YakAction::Uninstall);
    assert_eq!(uninstall.executable, PathBuf::from(YAK_EXE));
    assert_eq!(uninstall.arguments, ["uninstall", "rhino-mcp-bridge"]);
    assert!(!uninstall.use_shell);
}

#[derive(Default)]
struct FakeYakRunner {
    commands: Mutex<Vec<desktop_core::plugins::rhino::yak::YakCommand>>,
}

impl desktop_core::plugins::rhino::yak::YakProcessRunner for FakeYakRunner {
    fn run(
        &self,
        command: desktop_core::plugins::rhino::yak::YakCommand,
    ) -> Result<
        desktop_core::plugins::rhino::yak::YakOutput,
        desktop_core::plugins::host::types::PluginError,
    > {
        let is_list = command.arguments == ["list"];
        self.commands.lock().unwrap().push(command);
        Ok(desktop_core::plugins::rhino::yak::YakOutput {
            stdout: if is_list {
                b"Package directory: C:\\Rhino\\packages\\8.0\n\nrhino-mcp-bridge (0.1.0)\n"
                    .to_vec()
            } else {
                Vec::new()
            },
        })
    }
}

#[test]
fn fake_process_adapter_observes_only_the_three_fixed_yak_operations() {
    let runner = Arc::new(FakeYakRunner::default());
    let client =
        desktop_core::plugins::rhino::yak::YakClient::new(PathBuf::from(YAK_EXE), runner.clone());
    client.install(PathBuf::from(YAK_FILE).as_path()).unwrap();
    assert_eq!(client.list().unwrap()[0].package_id, "rhino-mcp-bridge");
    client.uninstall().unwrap();

    let commands = runner.commands.lock().unwrap();
    assert_eq!(commands.len(), 3);
    assert_eq!(commands[0].arguments, ["install", YAK_FILE]);
    assert_eq!(commands[1].arguments, ["list"]);
    assert_eq!(commands[2].arguments, ["uninstall", "rhino-mcp-bridge"]);
    assert!(commands.iter().all(|command| !command.use_shell));
}

#[test]
fn yak_list_requires_rhino_8_header_and_validates_managed_package() {
    assert_eq!(
        parse_yak_list(
            "Package directory: C:\\Rhino\\packages\\8.0\r\n\r\nDlubal-plugin (8.614.9.2)\r\nrhino-mcp-bridge (0.1.0)\r\nrhinomcp (0.4.1.1)\r\n"
        )
        .unwrap(),
        vec![YakPackageV1 {
            package_id: "rhino-mcp-bridge".into(),
            version: Version::parse("0.1.0").unwrap(),
        }]
    );

    for invalid in [
        "rhino-mcp-bridge (0.1.0)\n",
        "Package directory: C:\\Rhino\\packages\\8.0\nrhino-mcp-bridge 0.1.0\n",
        "Package directory: C:\\Rhino\\packages\\8.0\nrhino-mcp-bridge (not-a-version)\n",
        "Package directory: C:\\Rhino\\packages\\8.0\nrhino-mcp-bridge (0.1.0)\nrhino-mcp-bridge (0.1.0)\n",
        "Package directory: C:\\Rhino\\packages\\8.0\nunexpected Yak output\n",
    ] {
        assert!(parse_yak_list(invalid).is_err(), "{invalid:?}");
    }
}

#[test]
fn yak_list_output_is_bounded_before_parsing() {
    let oversized = "x".repeat(MAX_YAK_OUTPUT + 1);
    assert!(parse_yak_list(&oversized).is_err());
}

#[test]
fn yak_list_accepts_non_utf8_package_directory_without_relaxing_managed_identity() {
    let output = b"Package directory: C:\\Users\\\xce\xd2\xb0\xae\\packages\\8.0\r\n\r\nrhino-mcp-bridge (0.1.0)\r\n";
    assert_eq!(
        parse_yak_list_bytes(output).unwrap(),
        vec![YakPackageV1 {
            package_id: "rhino-mcp-bridge".into(),
            version: Version::parse("0.1.0").unwrap(),
        }]
    );
    let malformed =
        b"Package directory: C:\\Users\\\xce\xd2\\packages\\8.0\r\nrhino-mcp-bridge (0.1.0\r\n";
    assert_eq!(
        parse_yak_list_bytes(malformed),
        Err(desktop_core::plugins::host::types::PluginError::InvalidContract)
    );
}

#[cfg(windows)]
#[test]
#[ignore = "requires local Rhino Yak; set RHINO_YAK_READONLY_TEST_EXE"]
fn local_yak_list_is_readable_when_opted_in() {
    let executable = std::env::var_os("RHINO_YAK_READONLY_TEST_EXE")
        .expect("set RHINO_YAK_READONLY_TEST_EXE to the local Yak.exe");
    let packages = YakClient::new(PathBuf::from(executable), Arc::new(SystemYakRunner))
        .list()
        .expect("local Yak list must be readable");
    assert!(packages
        .iter()
        .any(|package| package.package_id == "rhino-mcp-bridge"));
}

fn native() -> NativeIdentityV1 {
    NativeIdentityV1 {
        package_id: "rhino-mcp-bridge".into(),
        version: Version::parse("0.1.0").unwrap(),
        sha256: format!("sha256:{}", "a".repeat(64)),
    }
}

fn release() -> ReleaseIdentityV1 {
    ReleaseIdentityV1 {
        package_id: "rhino".into(),
        version: Version::parse("0.1.0").unwrap(),
        sha256: format!("sha256:{}", "b".repeat(64)),
    }
}

#[test]
fn native_install_journal_persists_only_safe_identity_and_phase() {
    let root = tempfile::tempdir().unwrap();
    let path = root.path().join("native-install.json");
    for phase in [
        JournalPhase::Verified,
        JournalPhase::NativeInstalling,
        JournalPhase::NativeInstalled,
        JournalPhase::Committed,
    ] {
        let journal = NativeInstallJournalV1::new(release(), None, native(), phase);
        journal.write_atomic(&path).unwrap();
        assert_eq!(NativeInstallJournalV1::read(&path).unwrap(), Some(journal));
    }

    let contents = fs::read_to_string(path.with_extension("jsonl")).unwrap();
    for forbidden in ["C:\\", "Yak.exe", "command", "token", "password"] {
        assert!(!contents.contains(forbidden), "journal leaked {forbidden}");
    }
    let snapshots: Vec<serde_json::Value> = contents
        .lines()
        .map(|line| serde_json::from_str(line).unwrap())
        .collect();
    assert!(snapshots
        .iter()
        .any(|snapshot| snapshot["payload"]["phase"] == "nativeInstalled"));
    assert_eq!(snapshots.last().unwrap()["payload"]["phase"], "committed");
}

#[test]
fn recovery_commits_exact_native_aborts_absent_and_repairs_conflicts() {
    let journal =
        NativeInstallJournalV1::new(release(), None, native(), JournalPhase::NativeInstalled);
    let installed = vec![YakPackageV1 {
        package_id: "rhino-mcp-bridge".into(),
        version: Version::parse("0.1.0").unwrap(),
    }];
    assert_eq!(
        recover_native_install(Some(&journal), None, &installed),
        NativeRecoveryAction::CommitTarget
    );
    assert_eq!(
        recover_native_install(Some(&journal), None, &[]),
        NativeRecoveryAction::AbortKeepPrevious
    );
    let conflict = vec![YakPackageV1 {
        package_id: "rhino-mcp-bridge".into(),
        version: Version::parse("0.2.0").unwrap(),
    }];
    assert_eq!(
        recover_native_install(Some(&journal), None, &conflict),
        NativeRecoveryAction::RepairRequired
    );
    assert_eq!(
        recover_native_install(
            Some(&journal),
            None,
            &[installed[0].clone(), conflict[0].clone()]
        ),
        NativeRecoveryAction::RepairRequired
    );
}

#[test]
fn absent_journal_and_matching_committed_release_are_normal() {
    let committed = CommittedNativeIdentity {
        release: release(),
        native: native(),
    };
    let installed = vec![YakPackageV1 {
        package_id: "rhino-mcp-bridge".into(),
        version: Version::parse("0.1.0").unwrap(),
    }];
    assert_eq!(
        recover_native_install(None, Some(&committed), &installed),
        NativeRecoveryAction::Consistent
    );
    assert_eq!(
        recover_native_install(None, None, &[]),
        NativeRecoveryAction::Consistent
    );
    assert_eq!(
        recover_native_install(None, Some(&committed), &[]),
        NativeRecoveryAction::RepairRequired
    );
}

#[test]
fn foreign_native_journal_cannot_authorize_recovery_or_replacement() {
    let installed = vec![YakPackageV1 {
        package_id: "rhino-mcp-bridge".into(),
        version: Version::parse("0.1.0").unwrap(),
    }];
    for foreign_native in [false, true] {
        let mut journal =
            NativeInstallJournalV1::new(release(), None, native(), JournalPhase::Committed);
        if foreign_native {
            journal.expected_native.package_id = "another-native-package".into();
        } else {
            journal.target_release.package_id = "another-source-package".into();
        }
        assert!(journal.validate().is_err());
        assert_eq!(
            recover_native_install(Some(&journal), None, &installed),
            NativeRecoveryAction::RepairRequired
        );
    }
}
