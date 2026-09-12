#[test]
fn main_window_disables_the_builtin_path_bearing_drag_events() {
    let config: tauri::Config =
        serde_json::from_str(include_str!("../tauri.conf.json")).expect("valid Tauri config");
    let main = config
        .app
        .windows
        .iter()
        .find(|window| window.label == "main")
        .expect("main window");
    assert!(
        !main.drag_drop_enabled,
        "Tauri 2.11.2 broadcasts Enter/Drop paths to WebView listeners; Phase 1 is picker-only"
    );
}
