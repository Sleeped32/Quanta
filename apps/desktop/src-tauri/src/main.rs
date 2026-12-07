use quanta_desktop_host::catalog::Catalog;
use quanta_desktop_host::runtime::{Runtime, Snapshot};
use std::{path::PathBuf, sync::Mutex};
use tauri::{Manager, State, webview::PageLoadEvent};

struct CatalogState(Option<Catalog>);

type RuntimeState = Mutex<Option<Runtime>>;

#[tauri::command]
fn catalog_version(state: State<'_, CatalogState>) -> Result<u32, &'static str> {
    state.0.as_ref().and_then(|catalog| catalog.version().ok())
        .ok_or("Quanta could not open the local catalog. Check private app data permissions or restore a verified copy.")
}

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
            let catalog = app.path().app_local_data_dir().ok().and_then(|path| {
                std::fs::create_dir_all(&path).ok()?;
                Catalog::open(&path.join("private")).ok()
            });
            app.manage(CatalogState(catalog));
            let path = std::env::var_os("QUANTA_PYTHON").map(PathBuf::from);
            app.manage(Mutex::new(Runtime::start(path).ok()));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            python_status,
            python_restart,
            catalog_version
        ])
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
