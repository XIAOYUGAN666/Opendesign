#![cfg(windows)]

use desktop_core::plugins::rhino::bridge_control::{
    create_control_pipe_server, inspect_process, validate_control_pipe_acl, CONTROL_PIPE_PATH,
};
use tokio::net::windows::named_pipe::ClientOptions;

#[tokio::test]
#[ignore = "opt-in local Windows named-pipe ACL and OS client-identity test"]
async fn secure_control_pipe_has_the_restricted_acl_and_reports_the_kernel_client_pid() {
    let mut server = create_control_pipe_server().expect("create fixed Rhino control pipe");
    validate_control_pipe_acl(&server)
        .expect("DACL is restricted to this logon SID and LocalSystem");

    let client = ClientOptions::new()
        .open(CONTROL_PIPE_PATH)
        .expect("same-logon client can connect");
    server
        .connect()
        .await
        .expect("accept overlapped pipe connection");
    assert_eq!(
        server
            .client_process_id()
            .expect("OS supplies the actual client PID"),
        std::process::id()
    );

    drop(client);
}

#[test]
#[ignore = "opt-in read-only inspection of a live Rhino PID"]
fn live_rhino_process_can_be_queried_and_waited_on() {
    let pid: u32 = std::env::var("RHINO_BRIDGE_READONLY_TEST_PID")
        .expect("set RHINO_BRIDGE_READONLY_TEST_PID to a running Rhino process")
        .parse()
        .expect("Rhino PID must be an integer");
    let evidence = inspect_process(pid).expect("inspect live Rhino process");
    assert_eq!(evidence.process_id, pid);
    assert!(evidence.is_alive);
    assert!(evidence.image_path.is_file());
}
