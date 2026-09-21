#![cfg(windows)]

use desktop_core::plugins::rhino::bridge_control::{
    create_control_pipe_server, validate_control_pipe_acl, CONTROL_PIPE_PATH,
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
