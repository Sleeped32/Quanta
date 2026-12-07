use quanta_desktop_host::runtime::{Runtime, Snapshot};
use std::{path::PathBuf, sync::Mutex};
use tauri::{Manager, State, webview::PageLoadEvent};

type RuntimeState = Mutex<Option<Runtime>>;

#[tauri::command]
fn python_status(state: State<'_, RuntimeState>) -> Result<Snapshot, &'static str> {
    state
        .lock()
        .map_err(|_| "The Python supervisor is unavailable.")?
        .as_ref()
        .map(Runtime::snapshot)
        .ok_or("The Python supervisor has stopped.")
}

#[tauri::command]
fn python_restart(state: State<'_, RuntimeState>) -> Result<(), &'static str> {
    state
        .lock()
        .map_err(|_| "The Python supervisor is unavailable.")?
        .as_ref()
        .ok_or("The Python supervisor has stopped.")?
        .restart()
}

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let path = std::env::var_os("QUANTA_PYTHON").map(PathBuf::from);
            app.manage(Mutex::new(Runtime::start(path).ok()));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![python_status, python_restart])
        .on_page_load(|_, payload| {
            if payload.event() == PageLoadEvent::Finished {
                eprintln!("quanta: desktop document loaded");
            }
        })
        .build(tauri::generate_context!())
        .expect("failed to build the Quanta desktop shell")
        .run(|app, event| {
            if let tauri::RunEvent::Exit = event {
                let state = app.state::<RuntimeState>();
                let runtime = state
                    .lock()
                    .unwrap_or_else(|error| error.into_inner())
                    .take();
                drop(runtime);
            }
        });
}
