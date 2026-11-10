use tauri::{webview::NewWindowResponse, App, Url, WebviewWindow, WebviewWindowBuilder};
use tauri_plugin_opener::OpenerExt;

fn same_app_origin(url: &Url, origin: &Url) -> bool {
    url.scheme() == origin.scheme()
        && url.host() == origin.host()
        && url.port_or_known_default() == origin.port_or_known_default()
        && url.username().is_empty()
        && url.password().is_none()
}

pub(crate) fn create(app: &App) -> tauri::Result<()> {
    let config = app.config();
    let window = config
        .app
        .windows
        .iter()
        .find(|window| window.label == "main")
        .expect("main window must be configured");
    let packaged_scheme = if window.use_https_scheme {
        "https"
    } else {
        "http"
    };
    let packaged = if cfg!(windows) || cfg!(target_os = "android") {
        format!("{packaged_scheme}://tauri.localhost")
    } else {
        "tauri://localhost".to_string()
    };
    let origin = if tauri::is_dev() {
        config.build.dev_url.clone()
    } else {
        None
    }
    .unwrap_or_else(|| Url::parse(&packaged).expect("built-in app URL"));
    let main = WebviewWindowBuilder::from_config(app, window)?
        .on_navigation(move |url| same_app_origin(url, &origin))
        .on_new_window(|_, _| NewWindowResponse::Deny)
        .build()?;
    #[cfg(windows)]
    main.with_webview(|webview| {
        // This is the main WebView's settings object, accessed on its UI thread.
        let result = unsafe {
            webview
                .controller()
                .CoreWebView2()
                .and_then(|view| view.Settings())
                .and_then(|settings| settings.SetAreDefaultContextMenusEnabled(false))
        };
        if result.is_err() {
            eprintln!("[window] could not disable WebView default context menus");
        }
    })?;
    #[cfg(not(windows))]
    let _ = main;
    Ok(())
}

#[tauri::command]
pub(crate) async fn open_external_url(
    window: WebviewWindow,
    url: String,
) -> Result<(), &'static str> {
    let url = Url::parse(&url).map_err(|_| "invalid_external_url")?;
    if window.label() != "main"
        || !matches!(url.scheme(), "http" | "https")
        || !url.has_host()
        || !url.username().is_empty()
        || url.password().is_some()
    {
        return Err("invalid_external_url");
    }
    window
        .opener()
        .open_url(url.as_str(), None::<&str>)
        .map_err(|_| "external_url_open_failed")
}

#[tauri::command]
pub(crate) async fn show_window_system_menu(window: WebviewWindow) -> Result<(), &'static str> {
    if window.label() != "main" {
        return Err("window_menu_unavailable");
    }
    #[cfg(windows)]
    {
        let target = window.clone();
        window
            .run_on_main_thread(move || {
                if let Ok(handle) = target.hwnd() {
                    show_system_menu(handle.0);
                }
            })
            .map_err(|_| "window_menu_unavailable")
    }
    #[cfg(not(windows))]
    Err("window_menu_unavailable")
}

#[cfg(windows)]
fn show_system_menu(hwnd: windows_sys::Win32::Foundation::HWND) {
    use windows_sys::Win32::{Foundation::POINT, UI::WindowsAndMessaging::*};

    // Windows owns the menu and its translated labels. Send the selected
    // system command back to the same top-level window.
    unsafe {
        let menu = GetSystemMenu(hwnd, 0);
        let mut cursor = POINT::default();
        if menu.is_null() || GetCursorPos(&mut cursor) == 0 {
            return;
        }
        let maximized = IsZoomed(hwnd) != 0;
        let minimized = IsIconic(hwnd) != 0;
        let style = GetWindowLongW(hwnd, GWL_STYLE) as u32;
        for (command, enabled) in [
            (SC_RESTORE, maximized || minimized),
            (SC_MOVE, !maximized && !minimized),
            (
                SC_SIZE,
                !maximized && !minimized && style & WS_THICKFRAME != 0,
            ),
            (SC_MINIMIZE, !minimized && style & WS_MINIMIZEBOX != 0),
            (SC_MAXIMIZE, !maximized && style & WS_MAXIMIZEBOX != 0),
        ] {
            EnableMenuItem(
                menu,
                command,
                MF_BYCOMMAND | if enabled { MF_ENABLED } else { MF_GRAYED },
            );
        }
        SetForegroundWindow(hwnd);
        let command = TrackPopupMenu(
            menu,
            TPM_RETURNCMD | TPM_RIGHTBUTTON,
            cursor.x,
            cursor.y,
            0,
            hwnd,
            std::ptr::null(),
        );
        if command != 0 {
            PostMessageW(hwnd, WM_SYSCOMMAND, command as usize, 0);
        }
        PostMessageW(hwnd, WM_NULL, 0, 0);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn window_navigation_stays_on_the_configured_app_origin() {
        for app_url in [
            "http://localhost:3000",
            "http://tauri.localhost",
            "tauri://localhost",
        ] {
            let app = Url::parse(app_url).unwrap();
            assert!(same_app_origin(&app.join("/knowledge").unwrap(), &app));
            for external in [
                "https://docs.langchain.com/",
                "http://localhost:3001",
                "http://tauri.localhost.evil.test/",
                "file:///C:/local",
                "about:blank",
            ] {
                assert!(!same_app_origin(&Url::parse(external).unwrap(), &app));
            }
        }
    }
}
