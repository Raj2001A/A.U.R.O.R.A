/// Aurora Desktop — Tauri v2 Application Core
///
/// Responsibilities:
/// 1. Spawn the FastAPI/Uvicorn server as a background child process on startup.
/// 2. Kill it gracefully when the window is closed.
/// 3. Add a system tray icon with Show/Quit menu.
/// 4. Register Ctrl+Shift+A global hotkey to toggle window visibility.

use std::process::{Child, Command};
use std::sync::{Arc, Mutex};

use tauri::{
    menu::{Menu, MenuItem},
    tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent},
    AppHandle, Emitter, Listener, Manager, Runtime,
};
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};

// ─── Server State ────────────────────────────────────────────────────────────

struct ServerHandle(Arc<Mutex<Option<Child>>>);

/// Spawn `python -m uvicorn aurora_app.main:app` in the `r:\MyAI` directory.
/// Returns an Arc<Mutex<Option<Child>>> so the app's cleanup hook can kill it.
fn start_aurora_server() -> Arc<Mutex<Option<Child>>> {
    // Find the venv python interpreter — fall back to plain `python`
    let python = if cfg!(target_os = "windows") {
        r"r:\MyAI\venv\Scripts\python.exe"
    } else {
        "r:/MyAI/venv/bin/python"
    };

    let child = Command::new(python)
        .args([
            "-m",
            "uvicorn",
            "aurora_app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ])
        .current_dir(r"r:\MyAI")
        // Redirect stdout/stderr so no console window pops up
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .spawn();

    match child {
        Ok(c) => {
            println!("[Aurora] FastAPI server started (PID {})", c.id());
            Arc::new(Mutex::new(Some(c)))
        }
        Err(e) => {
            eprintln!("[Aurora] Failed to start server: {e}");
            Arc::new(Mutex::new(None))
        }
    }
}

// ─── Tray ────────────────────────────────────────────────────────────────────

fn build_tray<R: Runtime>(app: &AppHandle<R>) -> tauri::Result<()> {
    let show = MenuItem::with_id(app, "show", "Show Aurora", true, None::<&str>)?;
    let quit = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
    let menu = Menu::with_items(app, &[&show, &quit])?;

    TrayIconBuilder::with_id("aurora_tray")
        .icon(app.default_window_icon().unwrap().clone())
        .menu(&menu)
        .tooltip("A.U.R.O.R.A — Click to toggle")
        .on_menu_event(|app, event| match event.id.as_ref() {
            "show" => {
                if let Some(win) = app.get_webview_window("main") {
                    let _ = win.show();
                    let _ = win.set_focus();
                }
            }
            "quit" => {
                app.exit(0);
            }
            _ => {}
        })
        .on_tray_icon_event(|tray, event| {
            if let TrayIconEvent::Click {
                button: MouseButton::Left,
                button_state: MouseButtonState::Up,
                ..
            } = event
            {
                let app = tray.app_handle();
                if let Some(win) = app.get_webview_window("main") {
                    if win.is_visible().unwrap_or(false) {
                        let _ = win.hide();
                    } else {
                        let _ = win.show();
                        let _ = win.set_focus();
                    }
                }
            }
        })
        .build(app)?;

    Ok(())
}

// ─── Global Shortcut ─────────────────────────────────────────────────────────

fn register_hotkey<R: Runtime>(app: &AppHandle<R>) -> tauri::Result<()> {
    // Ctrl+Shift+A  →  toggle window
    let shortcut = Shortcut::new(Some(Modifiers::CONTROL | Modifiers::SHIFT), Code::KeyA);
    let app_handle = app.clone();

    if let Err(e) = app.global_shortcut().on_shortcut(shortcut, move |_app, _shortcut, event| {
        if event.state() == ShortcutState::Pressed {
            if let Some(win) = app_handle.get_webview_window("main") {
                if win.is_visible().unwrap_or(false) {
                    let _ = win.hide();
                } else {
                    let _ = win.show();
                    let _ = win.set_focus();
                }
            }
        }
    }) {
        eprintln!("[Aurora] Failed to register global shortcut: {}", e);
    }

    Ok(())
}

// ─── Entry Point ─────────────────────────────────────────────────────────────

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    // 1. Boot the Python server before the window appears
    let server_handle = start_aurora_server();

    // Give the server a moment to start before the webview loads
    std::thread::sleep(std::time::Duration::from_millis(1500));

    let server_for_exit = server_handle.clone();

    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .manage(ServerHandle(server_handle))
        .setup(|app| {
            // Build the system tray
            build_tray(app.handle())?;
            // Register Ctrl+Shift+A hotkey
            register_hotkey(app.handle())?;
            Ok(())
        })
        .on_window_event(move |_window, event| {
            // When the window is closed, kill the FastAPI server
            if let tauri::WindowEvent::Destroyed = event {
                if let Ok(mut guard) = server_for_exit.lock() {
                    if let Some(ref mut child) = *guard {
                        let _ = child.kill();
                        println!("[Aurora] FastAPI server stopped.");
                    }
                }
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running Aurora desktop application");
}
