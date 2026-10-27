// These commands are synthetic fixture values, not alternate business contracts.
// They exist only inside the lifecycle owner's cfg(test) + native-http-test include.
#[tauri::command]
fn get_api_server_status() -> serde_json::Value {
    serde_json::json!({"phase":"ready","connection":{
        "apiServerUrl":std::env::var("AGENT_HTTP_NATIVE_FIXTURE_ORIGIN").unwrap(),
        "publicAccessToken":"a".repeat(64)
    }})
}
#[tauri::command]
fn get_application_permission_profile(
) -> crate::permission_profile::ApplicationPermissionProfileSnapshot {
    crate::permission_profile::ApplicationPermissionProfileSnapshot {
        record: crate::permission_profile::ApplicationPermissionProfile {
            profile: crate::permission_profile::PermissionProfile::AskUser,
            revision: 1,
            schema_version: 1,
            updated_at: "2026-10-25T00:00:00Z".into(),
        },
    }
}
#[tauri::command]
fn list_plugins() -> Vec<crate::plugins::host::types::PluginViewV2> {
    Vec::new()
}
#[tauri::command]
fn list_package_skill_references() -> Vec<crate::plugins::local_skill_package::PackageSkillReferenceV1> {
    Vec::new()
}

// Included only in the lifecycle owner's cfg(test) module. This starts a real,
// isolated WebView with production IPC handlers and a synthetic ready endpoint.
#[test]
#[ignore = "requires the owner-scoped native-agent-http.mjs runner and Windows WebView2"]
fn native_agent_http_webview_fixture() {
    use tauri::Manager;

    let origin = std::env::var("AGENT_HTTP_NATIVE_FIXTURE_ORIGIN").expect("fixture origin");
    let root = std::path::PathBuf::from(
        std::env::var_os("AGENT_HTTP_NATIVE_FIXTURE_ROOT").expect("fixture root"),
    );
    let temp = std::env::temp_dir().canonicalize().expect("temporary root");
    let root = root.canonicalize().expect("fixture root exists");
    assert_eq!(root.parent(), Some(temp.as_path()));
    assert!(root
        .file_name()
        .unwrap()
        .to_str()
        .unwrap()
        .starts_with("agent-http-native-"));
    assert!(root.join("owner.json").is_file());
    let port = origin
        .strip_prefix("http://127.0.0.1:")
        .and_then(|port| port.parse::<u16>().ok())
        .filter(|port| *port != 0)
        .expect("canonical loopback origin");
    assert_eq!(origin, format!("http://127.0.0.1:{port}"));
    let connection = AgentServerConnection::loopback_with_ui_access_token(
        port,
        super::super::AgentUiAccessToken::from_secret("native-fixture-ui-token"),
    );
    let core = fixture(
        FakeAllocator::default(),
        FakeLauncher::with_children([]),
        FakeReadiness::new([], ReadinessObservation::Ready),
        Duration::from_secs(1),
        Duration::from_secs(1),
        Duration::from_secs(1),
    );
    let ready = AgentServerLifecycleSnapshot::Ready { connection };
    tauri::async_runtime::block_on(async {
        core.state.lock().await.snapshot = ready.clone();
    });
    core.http_transport.update_connection(&ready);
    let state = AgentServerLifecycleState {
        core,
        credentials: Ok(AgentServerCredentials::generate().expect("fixture credentials")),
    };
    let mut context = tauri::generate_context!();
    context.config_mut().identifier = "ai.opendesign.desktop.http-fixture".into();
    context.config_mut().build.dev_url = Some(origin.parse().unwrap());
    context.config_mut().app.windows.clear();
    let window_origin = origin.clone();
    let app = tauri::Builder::default()
        .any_thread()
        .manage(state)
        .setup(move |app| {
            tauri::WebviewWindowBuilder::new(
                app,
                "main",
                tauri::WebviewUrl::External(window_origin.parse().unwrap()),
            )
            .title("OpenDesign — native HTTP fixture")
            .data_directory(root.join("webview"))
            .visible(false)
            .build()?;
            let deadline = app.handle().clone();
            tauri::async_runtime::spawn(async move {
                tokio::time::sleep(Duration::from_secs(60)).await;
                deadline.exit(2);
            });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            crate::agent_server::commands::get_agent_server_status,
            get_api_server_status,
            get_application_permission_profile,
            list_plugins,
            list_package_skill_references,
            crate::agent_server::http_transport::create_agent_http_request,
            crate::agent_server::http_transport::send_agent_http_request,
            crate::agent_server::http_transport::read_agent_http_body,
            crate::agent_server::http_transport::cancel_agent_http_request,
        ])
        .build(context)
        .expect("build isolated native fixture");
    app.run(|app, event| {
        if matches!(event, tauri::RunEvent::Exit) {
            let state = app.state::<AgentServerLifecycleState>();
            tauri::async_runtime::block_on(state.shutdown_for_exit()).expect("fixture cleanup");
        }
    });
}
