use opendesign_desktop_host::services::mcp_tool_visibility::{
    visibility_control_path, visibility_request_body,
};

#[test]
fn visibility_control_path_is_local_fastmcp_route() {
    assert_eq!(
        visibility_control_path("http://127.0.0.1:8765/mcp"),
        "/opendesign/visibility/tools"
    );
}

#[test]
fn visibility_request_body_uses_tool_name_and_enabled_flag() {
    let body = visibility_request_body("dlubal_rfem_run_rfem_script", false);

    assert_eq!(
        body,
        r#"{"toolName":"dlubal_rfem_run_rfem_script","enabled":false}"#
    );
}
